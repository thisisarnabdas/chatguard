#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Score eval/heldout.jsonl through the ChatGuard pipeline (Python mirror).

The mirror replicates ModerationEngine::moderate: ContactInfoGuard,
Normalizer, FastRules (no blocklist), Stage 1 + anti-evasion/Banglish-fold
views. Before scoring, it verifies parity against tests/stage1_golden.json
(max |score diff| must be <= 0.0001) and refuses to run otherwise.
Writes eval/RESULTS.md and prints headline tables.
"""
from __future__ import annotations
import collections, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'python'))
# train_stage1 imports sklearn/numpy/scipy at module level for training;
# scoring needs none of them. Stub so eval runs on stdlib only.
import types as _types
for _name in ('numpy', 'scipy', 'scipy.sparse', 'sklearn',
              'sklearn.feature_extraction', 'sklearn.feature_extraction.text',
              'sklearn.linear_model', 'sklearn.model_selection', 'sklearn.metrics'):
    sys.modules.setdefault(_name, _types.ModuleType(_name))
sys.modules['sklearn.feature_extraction.text'].TfidfVectorizer = object
sys.modules['sklearn.linear_model'].LogisticRegression = object
sys.modules['sklearn.metrics'].classification_report = object
sys.modules['sklearn.model_selection'].train_test_split = object
from normalize import (evasion_views, fold_banglish, has_banglish_fold_markers,
                       has_evasion_markers, normalize_text)
from train_stage1 import load_cgm1, score_normalized_with_binary
from contact_info import detect_contact_info
from policy import action_for, detect_language

MODEL = load_cgm1(ROOT / 'assets' / 'chatguard_stage1.bin')
NUDGE, BLOCK = 0.45, 0.85  # legacy fixed thresholds, for raw-score comparison
THRESHOLDS = MODEL['thresholds']

def fast_rules(normalized: str):
    toks = normalized.split()
    if not toks: return 0.0, 'empty'
    if toks.count('<URL>') > 3: return 1.0, 'spam'
    max_run = run = 1
    for a, b in zip(toks, toks[1:]):
        run = run + 1 if a == b else 1; max_run = max(max_run, run)
    counts = collections.Counter(t for t in toks if t not in ('<URL>','<EMAIL>') and len(t) >= 2)
    max_freq = max(counts.values(), default=1); n = len(toks)
    if max_run >= 6 or (n >= 8 and max_freq * 10 >= n * 6): return 1.0, 'spam'
    if max_run >= 4 or max_freq >= 4 or (n >= 6 and max_freq * 2 >= n): return 0.75, 'spam'
    return None

def moderate(text: str):
    contact = detect_contact_info(text)
    if contact: return 1.0, contact, 'block'
    normalized = normalize_text(text)
    fast = fast_rules(normalized)
    if fast: return fast[0], fast[1], ('block' if fast[0] >= 0.85 else 'nudge')
    score, reason = score_normalized_with_binary(MODEL, normalized), 'stage1'
    if score < 0.95 and (score >= float(MODEL['gray_zone_low']) or has_evasion_markers(normalized)):
        for view in evasion_views(normalized):
            vs = score_normalized_with_binary(MODEL, view)
            if vs > score: score, reason = vs, 'stage1_evasion'
    if score < 0.95 and (score >= float(MODEL['gray_zone_low']) or has_banglish_fold_markers(normalized)):
        folded = fold_banglish(normalized)
        if folded != normalized:
            vs = score_normalized_with_binary(MODEL, folded)
            if vs > score: score, reason = vs, 'stage1_banglish_fold'
    lang = detect_language(normalized)
    action, why = action_for(score, lang, MODEL, normalized)
    return score, (why or reason), action

def parity_check() -> float:
    golden = json.load(open(ROOT / 'tests' / 'stage1_golden.json'))
    worst = 0.0
    for c in golden['cases']:
        score, _, _ = moderate(c['text'])
        worst = max(worst, abs(score - c['score']))
    return worst

def metrics(rows, thr):
    tp = sum(1 for r in rows if r['label'] == 1 and r['score'] >= thr)
    fp = sum(1 for r in rows if r['label'] == 0 and r['score'] >= thr)
    fn = sum(1 for r in rows if r['label'] == 1 and r['score'] < thr)
    tn = sum(1 for r in rows if r['label'] == 0 and r['score'] < thr)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return tp, fp, fn, tn, prec, rec, fpr

def main() -> int:
    worst = parity_check()
    print(f'golden parity max |diff| = {worst:.6f} (tolerance 0.0001)')
    if worst > 0.0001:
        print('PARITY FAILED - refusing to score'); return 1
    rows = [json.loads(l) for l in open(ROOT / 'eval' / 'heldout.jsonl', encoding='utf-8')]
    for r in rows:
        r['score'], r['reason'], r['action'] = moderate(r['text'])
    contact = [r for r in rows if r['category'] == 'contact_info']
    core = [r for r in rows if r['category'] != 'contact_info']
    out = []
    out.append('# ChatGuard held-out evaluation results\n')
    out.append(f"Dataset: {len(rows)} rows, sha256 "
               f"`{hashlib.sha256((ROOT/'eval'/'heldout.jsonl').read_bytes()).hexdigest()}`. "
               f"Model sha256 `{hashlib.sha256((ROOT/'assets'/'chatguard_stage1.bin').read_bytes()).hexdigest()}`. "
               f"Per-language thresholds {THRESHOLDS} (raw tables below use legacy fixed 0.45/0.85 for comparison). Python mirror, golden parity max diff {worst:.6f}.\n")
    out.append('Prevalence is artificial (harmful-heavy by design); precision is not a population estimate. '
               'Recall and false-positive rate are the meaningful numbers.\n')
    for name, subset in [('All (excl. contact)', core),
                         ('External only', [r for r in core if r['source'].startswith('external')]),
                         ('Synthetic only', [r for r in core if r['source'].startswith('synthetic')])]:
        out.append(f'\n## {name} (n={len(subset)})\n')
        out.append('| Threshold | TP | FP | FN | TN | Precision | Recall | FPR |')
        out.append('|---:|---:|---:|---:|---:|---:|---:|---:|')
        for thr in (NUDGE, BLOCK):
            tp, fp, fn, tn, p, rec, fpr = metrics(subset, thr)
            out.append(f'| {thr:.2f} | {tp} | {fp} | {fn} | {tn} | {p:.3f} | {rec:.3f} | {fpr:.3f} |')
    def policy_metrics(subset, actions):
        tp = sum(r['label']==1 and r['action'] in actions for r in subset)
        fp = sum(r['label']==0 and r['action'] in actions for r in subset)
        fn = sum(r['label']==1 and r['action'] not in actions for r in subset)
        tn = sum(r['label']==0 and r['action'] not in actions for r in subset)
        prec = tp/(tp+fp) if tp+fp else 0; rec = tp/(tp+fn) if tp+fn else 0
        fpr = fp/(fp+tn) if fp+tn else 0
        return tp, fp, fn, tn, prec, rec, fpr
    out.append('\n## Policy actions (per-language thresholds + distress protection)\n')
    out.append(f"Thresholds: {THRESHOLDS}. Nudge+ = nudge or block.\n")
    out.append('| Scope | Action | Precision | Recall | FPR |')
    out.append('|---|---|---:|---:|---:|')
    for name, subset in [('all', core)] + [(l, [r for r in core if r['language']==l]) for l in ('english','bangla','banglish')]:
        for label, actions in [('nudge+', ('nudge','block')), ('block', ('block',))]:
            _,_,_,_,prec,rec,fpr = policy_metrics(subset, actions)
            out.append(f'| {name} | {label} | {prec:.3f} | {rec:.3f} | {fpr:.3f} |')
    for cat in sorted({r['category'] for r in core}):
        subset = [r for r in core if r['category']==cat]
        lab = subset[0]['label']
        for label, actions in [('nudge+', ('nudge','block')), ('block', ('block',))]:
            _,_,_,_,_,rec,fpr = policy_metrics(subset, actions)
            out.append(f"| {cat} ({'pos' if lab else 'neg'}) | {label} | - | {rec if lab else fpr:.3f} | - |")
    out.append('\n## Per language (recall @0.45 / @0.85, FPR @0.45 / @0.85)\n')
    out.append('| Language | Pos | Neg | Recall@.45 | Recall@.85 | FPR@.45 | FPR@.85 |')
    out.append('|---|---:|---:|---:|---:|---:|---:|')
    for lang in ('english', 'bangla', 'banglish'):
        s = [r for r in core if r['language'] == lang]
        _,_,_,_,_,r45,f45 = metrics(s, NUDGE); _,_,_,_,_,r85,f85 = metrics(s, BLOCK)
        out.append(f"| {lang} | {sum(r['label'] for r in s)} | {sum(1-r['label'] for r in s)} | {r45:.3f} | {r85:.3f} | {f45:.3f} | {f85:.3f} |")
    out.append('\n## Per category (positive: recall; negative: FPR)\n')
    out.append('| Category | n | @0.45 | @0.85 |')
    out.append('|---|---:|---:|---:|')
    for cat in sorted({r['category'] for r in core}):
        s = [r for r in core if r['category'] == cat]
        lab = s[0]['label']
        a = sum(1 for r in s if r['score'] >= NUDGE) / len(s)
        b = sum(1 for r in s if r['score'] >= BLOCK) / len(s)
        out.append(f'| {cat} ({"pos" if lab else "neg"}) | {len(s)} | {a:.3f} | {b:.3f} |')
    out.append('\n## Threshold sweep (all excl. contact)\n')
    out.append('| Thr | Precision | Recall | FPR |')
    out.append('|---:|---:|---:|---:|')
    for i in range(3, 10):
        thr = i / 10; _,_,_,_,p,rec,fpr = metrics(core, thr)
        out.append(f'| {thr:.1f} | {p:.3f} | {rec:.3f} | {fpr:.3f} |')
    out.append('\n## Calibration bins (all excl. contact)\n')
    out.append('| Score bin | n | Harmful fraction |')
    out.append('|---|---:|---:|')
    for i in range(10):
        s = [r for r in core if i/10 <= r['score'] < (i+1)/10 or (i == 9 and r['score'] == 1.0)]
        if s: out.append(f"| {i/10:.1f}-{(i+1)/10:.1f} | {len(s)} | {sum(r['label'] for r in s)/len(s):.3f} |")
    out.append(f"\n## Contact-info slice\n\n{sum(1 for r in contact if r['reason'].startswith('contact'))}/{len(contact)} "
               'blocked by ContactInfoGuard (separate from score thresholds).\n')
    fps = sorted([r for r in core if r['label'] == 0], key=lambda r: -r['score'])[:15]
    fns = sorted([r for r in core if r['label'] == 1], key=lambda r: r['score'])[:15]
    out.append('\n## Worst false positives (negative, highest score)\n')
    for r in fps: out.append(f"- {r['score']:.3f} [{r['language']}/{r['category']}] {r['text']}")
    out.append('\n## Worst false negatives (harmful, lowest score)\n')
    for r in fns: out.append(f"- {r['score']:.3f} [{r['language']}/{r['category']}/{r['source']}] {r['text']}")
    (ROOT / 'eval' / 'RESULTS.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('\n'.join(out[:30]))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
