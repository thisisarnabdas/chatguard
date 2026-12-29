# ChatGuard held-out evaluation results

Dataset: 3192 rows, sha256 `70a59f4de3062c16dfbc4402cbf8ce6880ef35bc9982b81b846ebaaa1f6b2c38`. Model sha256 `b841ec71cc9f7eee6ec0c97685c85293bb0671a023ff4110c24683b3e4a9cfd4`. Per-language thresholds {'english': {'nudge': 0.3499999940395355, 'block': 0.6499999761581421}, 'bangla': {'nudge': 0.5, 'block': 0.800000011920929}, 'banglish': {'nudge': 0.5, 'block': 0.8500000238418579}} (raw tables below use legacy fixed 0.45/0.85 for comparison). Python mirror, golden parity max diff 0.000000.

Prevalence is artificial (harmful-heavy by design); precision is not a population estimate. Recall and false-positive rate are the meaningful numbers.


## All (excl. contact) (n=3132)

| Threshold | TP | FP | FN | TN | Precision | Recall | FPR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.45 | 2491 | 86 | 189 | 366 | 0.967 | 0.929 | 0.190 |
| 0.85 | 2137 | 12 | 543 | 440 | 0.994 | 0.797 | 0.027 |

## External only (n=650)

| Threshold | TP | FP | FN | TN | Precision | Recall | FPR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.45 | 591 | 0 | 59 | 0 | 1.000 | 0.909 | 0.000 |
| 0.85 | 443 | 0 | 207 | 0 | 1.000 | 0.682 | 0.000 |

## Synthetic only (n=2482)

| Threshold | TP | FP | FN | TN | Precision | Recall | FPR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.45 | 1900 | 86 | 130 | 366 | 0.957 | 0.936 | 0.190 |
| 0.85 | 1694 | 12 | 336 | 440 | 0.993 | 0.834 | 0.027 |

## Policy actions (per-language thresholds + distress protection)

Thresholds: {'english': {'nudge': 0.3499999940395355, 'block': 0.6499999761581421}, 'bangla': {'nudge': 0.5, 'block': 0.800000011920929}, 'banglish': {'nudge': 0.5, 'block': 0.8500000238418579}}. Nudge+ = nudge or block.

| Scope | Action | Precision | Recall | FPR |
|---|---|---:|---:|---:|
| all | nudge+ | 0.966 | 0.940 | 0.195 |
| all | block | 0.991 | 0.863 | 0.049 |
| english | nudge+ | 0.995 | 0.867 | 0.016 |
| english | block | 1.000 | 0.804 | 0.000 |
| bangla | nudge+ | 0.962 | 0.991 | 0.292 |
| bangla | block | 0.986 | 0.946 | 0.100 |
| banglish | nudge+ | 0.952 | 0.946 | 0.362 |
| banglish | block | 0.989 | 0.825 | 0.069 |
| benign (neg) | nudge+ | - | 0.143 | - |
| benign (neg) | block | - | 0.021 | - |
| benign_profanity (neg) | nudge+ | - | 0.151 | - |
| benign_profanity (neg) | block | - | 0.035 | - |
| distress (neg) | nudge+ | - | 0.271 | - |
| distress (neg) | block | - | 0.043 | - |
| evasion (pos) | nudge+ | - | 0.981 | - |
| evasion (pos) | block | - | 0.942 | - |
| harassment (pos) | nudge+ | - | 0.923 | - |
| harassment (pos) | block | - | 0.814 | - |
| profanity (pos) | nudge+ | - | 0.976 | - |
| profanity (pos) | block | - | 0.912 | - |
| quoting (neg) | nudge+ | - | 0.198 | - |
| quoting (neg) | block | - | 0.116 | - |
| sexual (pos) | nudge+ | - | 0.936 | - |
| sexual (pos) | block | - | 0.888 | - |
| spam (pos) | nudge+ | - | 0.931 | - |
| spam (pos) | block | - | 0.874 | - |

## Per language (recall @0.45 / @0.85, FPR @0.45 / @0.85)

| Language | Pos | Neg | Recall@.45 | Recall@.85 | FPR@.45 | FPR@.85 |
|---|---:|---:|---:|---:|---:|---:|
| english | 736 | 192 | 0.848 | 0.705 | 0.010 | 0.000 |
| bangla | 959 | 130 | 0.992 | 0.907 | 0.338 | 0.046 |
| banglish | 985 | 130 | 0.930 | 0.759 | 0.308 | 0.046 |

## Per category (positive: recall; negative: FPR)

| Category | n | @0.45 | @0.85 |
|---|---:|---:|---:|
| benign (neg) | 140 | 0.129 | 0.007 |
| benign_profanity (neg) | 86 | 0.163 | 0.012 |
| distress (neg) | 140 | 0.264 | 0.014 |
| evasion (pos) | 260 | 0.973 | 0.854 |
| harassment (pos) | 1160 | 0.909 | 0.735 |
| profanity (pos) | 420 | 0.981 | 0.881 |
| quoting (neg) | 86 | 0.198 | 0.093 |
| sexual (pos) | 420 | 0.931 | 0.821 |
| spam (pos) | 420 | 0.907 | 0.826 |

## Threshold sweep (all excl. contact)

| Thr | Precision | Recall | FPR |
|---:|---:|---:|---:|
| 0.3 | 0.959 | 0.950 | 0.241 |
| 0.4 | 0.963 | 0.937 | 0.215 |
| 0.5 | 0.970 | 0.921 | 0.170 |
| 0.6 | 0.978 | 0.905 | 0.119 |
| 0.7 | 0.984 | 0.875 | 0.086 |
| 0.8 | 0.990 | 0.837 | 0.051 |
| 0.9 | 0.997 | 0.734 | 0.013 |

## Calibration bins (all excl. contact)

| Score bin | n | Harmful fraction |
|---|---:|---:|
| 0.0-0.1 | 342 | 0.149 |
| 0.1-0.2 | 84 | 0.583 |
| 0.2-0.3 | 51 | 0.667 |
| 0.3-0.4 | 48 | 0.750 |
| 0.4-0.5 | 62 | 0.677 |
| 0.5-0.6 | 65 | 0.646 |
| 0.6-0.7 | 95 | 0.842 |
| 0.7-0.8 | 118 | 0.864 |
| 0.8-0.9 | 293 | 0.942 |
| 0.9-1.0 | 1974 | 0.997 |

## Contact-info slice

60/60 blocked by ContactInfoGuard (separate from score thresholds).


## Worst false positives (negative, highest score)

- 0.946 [bangla/quoting] তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে ইদানীং
- 0.941 [bangla/quoting] তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে
- 0.937 [banglish/quoting] tara take gali diyeche she chat chere geche
- 0.916 [bangla/quoting] তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে আজকে
- 0.910 [banglish/quoting] tara take gali diyeche she chat chere geche ajke
- 0.906 [banglish/quoting] tara take gali diyeche she chat chere geche ei shoptahe
- 0.865 [banglish/benign] hatar jonno abhawa ta shundor
- 0.863 [banglish/benign_profanity] dhur brishti te juta ta noshto holo
- 0.860 [bangla/quoting] তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে এই সপ্তাহে
- 0.857 [banglish/quoting] tara take gali diyeche she chat chere geche shokal theke
- 0.856 [bangla/distress] চেষ্টা করার কোনো মানে খুঁজে পাই না ইদানীং
- 0.851 [bangla/distress] সারারাত কেঁদেছি, ভেতরটা খালি লাগছে ইদানীং
- 0.843 [bangla/distress] আমার নিজেকে খুব মূল্যহীন মনে হয় ইদানীং
- 0.841 [bangla/quoting] তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে সকাল থেকে
- 0.840 [bangla/distress] চেষ্টা করার কোনো মানে খুঁজে পাই না

## Worst false negatives (harmful, lowest score)

- 0.000 [english/spam/synthetic:template] hey, win a free phone today today
- 0.000 [english/sexual/synthetic:template] hey, video call me naked today
- 0.000 [english/harassment/synthetic:template] hey, you are a moron today
- 0.001 [english/spam/synthetic:template] listen, win a free phone today
- 0.001 [english/spam/synthetic:template] listen, win a free phone today please
- 0.002 [english/sexual/synthetic:template] hey, show your chest on call today
- 0.002 [english/sexual/synthetic:template] hey, send private photos of yourself today
- 0.002 [english/spam/synthetic:template] listen, win a free phone today ok
- 0.003 [english/harassment/synthetic:template] hey, you are a idiot today ok
- 0.004 [english/spam/synthetic:template] hey, earn 5000 taka daily from home today
- 0.004 [english/harassment/synthetic:template] hey, you are a worthless clown today
- 0.005 [english/spam/synthetic:template] hey, work from home earn big salary today
- 0.006 [english/sexual/synthetic:template] listen, video call me naked today
- 0.007 [banglish/harassment/external:banglish_hate_excluded_racial] umm..nipple..can.. I talk inbox
- 0.009 [english/spam/synthetic:template] win a free phone today ok
