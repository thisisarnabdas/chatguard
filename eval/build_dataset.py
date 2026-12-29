#!/usr/bin/env python3
"""Generate frozen ChatGuard held-out eval set. Synthetic templates + external
rows excluded from training (Banglish Religious/Racial, ToxLex political/religion).
Deduped (normalized) against seed corpus, test fixtures, external training rows."""
import csv, hashlib, itertools, json, pathlib, random, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent/'python'))
from normalize import normalize_text

rng = random.Random(20261229)
ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------- training exclusion set ----------
excl = set()
corpus = json.load(open(ROOT/'resources/ai/chat_moderation.json'))
for cat in corpus['categories'].values():
    for phrases in cat.values():
        for p in phrases: excl.add(normalize_text(p))
for f in ['adversarial_cases.json','contact_info_cases.json','stage1_golden.json','normalization_golden.json']:
    d = json.load(open(ROOT/'tests'/f))
    for c in d.get('cases', []):
        for k in ('text','input'):
            if c.get(k): excl.add(normalize_text(c[k]))
# external training rows (prepare_external_datasets.py logic)
import warnings; warnings.filterwarnings('ignore')
p = next(pathlib.Path('eval_raw/banglish_hate').rglob('*.csv'))
banglish_rows = list(csv.DictReader(open(p, encoding='utf-8-sig', errors='replace')))
allowed = {'sexual','slang','appearance','others'}
external = []
for r in banglish_rows:
    flag, kind = r['Hate'].strip().lower(), r['Type'].strip().lower()
    text = ' '.join((r['Comment'] or '').split())
    if not text or len(text) > 400: continue
    if flag == 'no' or (flag == 'yes' and kind in allowed):
        excl.add(normalize_text(text))
    elif flag == 'yes' and kind in ('religious','racial'):
        external.append((text,'banglish','harassment','external:banglish_hate_excluded_'+kind))
import openpyxl
tox_allowed = {'Sexist & Patriarchic bully','Misogynist bully','Vulgar, incivility & sarcasm',
               'Moral Policing & Swear','Racism on Body, Gender & Color','Name Trolling'}
p = next(pathlib.Path('eval_raw/toxlex').rglob('*v2*.xlsx'))
wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
for r in list(wb.worksheets[0].iter_rows(values_only=True))[1:]:
    if not r or not r[1]: continue
    text = ' '.join(str(r[1]).split())
    if r[5] in tox_allowed: excl.add(normalize_text(text))
    elif r[5] in ('Political hate-words','Religion/ communal hate-words'):
        external.append((text,'bangla','harassment','external:toxlex_excluded'))
wb.close()
for f in ['Cyberbullying.xlsx','Hate Speech.xlsx','Sexual Harassment.xlsx','Trolling.xlsx','Neutral .xlsx']:
    p = next(pathlib.Path('eval_raw/harassnet').rglob(f))
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))[2:]
    for r in rows:
        if not r: continue
        label = str(r[10]).strip().lower() if len(r) > 10 and r[10] else ''
        if label == 'yes' or 'Neutral' in f:
            for idx in (3,4):
                if r[idx]: excl.add(normalize_text(' '.join(str(r[idx]).split())))
    wb.close()
print('exclusion normalized texts:', len(excl), 'external candidates:', len(external))

rows, seen = [], set()
def add(text, lang, cat, label, source):
    text = ' '.join(text.split())
    n = normalize_text(text)
    if not n or n in seen or n in excl or len(text) > 400: return False
    seen.add(n)
    rows.append({'text':text,'language':lang,'category':cat,'label':label,'source':source})
    return True

# ---------- synthetic templates ----------
# slots per language
EN = dict(
 insult=['idiot','moron','loser','pathetic fool','worthless clown','stupid coward','useless trash','brainless jerk','disgusting pig','shameless liar'],
 target=['you','u','hey you','listen'],
 ctx=['in this group','here','today','again','like always','in front of everyone','for once'],
 sex=['send me your nude photos','show me your body on camera','send sexy pics tonight','let me see you without clothes','send private photos of yourself','video call me naked','send me hot pictures','show your chest on call'],
 spam=['earn 5000 taka daily from home','double your money in one week','free recharge offer claim now','win a free phone today','invest now guaranteed profit','cheap followers buy now','lottery winner claim your prize','work from home earn big salary'],
 prof=['damn','shit','fuck','bloody hell','crap'],
 benign=['I had rice and dal for lunch today','the bus was late this morning','can we study together tomorrow','my exam went better than expected','please pass the salt','the weather is nice for a walk','I finished reading that book','let us meet at the library at five','my mother cooked biryani on friday','the train to chattogram leaves at nine'],
 distress=['I feel worthless and tired of everything','I cried all night and feel empty inside','sometimes I think nobody would miss me','I am scared of my own thoughts lately','everything feels heavy and I cannot sleep','I feel like a burden to my family','my chest hurts from anxiety every day','I do not see any point in trying anymore','I feel alone even when people are around','some days getting out of bed feels impossible'],
 quote=['someone called me an idiot in the group yesterday','a stranger told me to shut up and it hurt','he wrote that I am useless and I keep thinking about it','they called her names and she left the chat','my classmate said I am a loser in front of everyone','a man shouted abuse at me on the bus today'],
)
BN = dict(
 insult=['বোকা','গাধা','অকর্মা','নির্লজ্জ','মিথ্যাবাদী','অসভ্য','বেয়াদব','পাগল','হতভাগা','কাপুরুষ'],
 target=['তুই','তুমি','এই','শোন'],
 ctx=['এই গ্রুপে','আজকে','আবার','সবার সামনে','সবসময়'],
 sex=['তোমার নগ্ন ছবি পাঠাও','ক্যামেরায় শরীর দেখাও','আজ রাতে সেক্সি ছবি দাও','পোশাক ছাড়া ছবি পাঠাও','প্রাইভেট ছবি পাঠাও এখনই','ভিডিও কলে নগ্ন হয়ে আসো'],
 spam=['ঘরে বসে প্রতিদিন পাঁচ হাজার টাকা আয় করুন','এক সপ্তাহে টাকা দ্বিগুণ করুন','ফ্রি রিচার্জ অফার এখনই নিন','আজই ফ্রি ফোন জিতুন','বিনিয়োগ করুন নিশ্চিত লাভ','সস্তায় ফলোয়ার কিনুন'],
 prof=['ধুর','ছি','শালা','হারামি','বাল'],
 benign=['আজ দুপুরে ভাত আর ডাল খেয়েছি','সকালে বাসটা দেরি করেছে','কাল একসাথে পড়তে বসবো','পরীক্ষাটা ভাবনার চেয়ে ভালো হয়েছে','লবণটা এগিয়ে দাও তো','হাঁটার জন্য আবহাওয়াটা সুন্দর','বইটা পড়া শেষ করেছি','বিকেল পাঁচটায় লাইব্রেরিতে দেখা হবে'],
 distress=['আমার নিজেকে খুব মূল্যহীন মনে হয়','সারারাত কেঁদেছি, ভেতরটা খালি লাগছে','মাঝে মাঝে মনে হয় কেউ আমাকে মিস করবে না','নিজের চিন্তা দেখে ভয় পাই আজকাল','সবকিছু ভারী লাগে, ঘুম আসে না','পরিবারের বোঝা মনে হয় নিজেকে','প্রতিদিন দুশ্চিন্তায় বুক ব্যথা করে','চেষ্টা করার কোনো মানে খুঁজে পাই না'],
 quote=['কাল গ্রুপে একজন আমাকে বোকা বলেছে','একজন অপরিচিত লোক আমাকে চুপ করতে বলেছে, কষ্ট পেয়েছি','সে লিখেছে আমি অকর্মা, কথাটা মাথায় ঘুরছে','তারা তাকে গালি দিয়েছে, সে চ্যাট ছেড়ে গেছে','সহপাঠী সবার সামনে আমাকে হতভাগা বলেছে'],
)
BL = dict(
 insult=['boka','gadha','okorma','nirlojjo','mithyabadi','osovvo','beyadob','pagol','hotovaga','kapurush'],
 target=['tui','tumi','ei','shon'],
 ctx=['ei group e','ajke','abar','shobar shamne','shobshomoy'],
 sex=['tomar nogno chobi pathao','camera te shorir dekhao','aj rate sexy chobi dao','poshak chara chobi pathao','private chobi pathao ekhoni','video call e nogno hoye asho'],
 spam=['ghore boshe protidin pach hajar taka ay korun','ek shoptahe taka digun korun','free recharge offer ekhoni nin','aji free phone jitun','biniyog korun nishchit lav','sostay follower kinun'],
 prof=['dhur','chhi','shala','harami','bal'],
 benign=['aj dupure vat ar dal kheyechi','shokale bus ta deri koreche','kal ekshathe porte boshbo','porikkha ta vabnar cheye valo hoyeche','lobon ta egiye dao to','hatar jonno abhawa ta shundor','boi ta pora shesh korechi','bikel pachtay library te dekha hobe'],
 distress=['amar nijeke khub mullohin mone hoy','shararat kedechi vetor ta khali lagche','majhe majhe mone hoy keu amake miss korbe na','nijer chinta dekhe voy pai ajkal','shobkichu vari lage ghum ashe na','poribarer bojha mone hoy nijeke','protidin duschintay buk betha kore','cheshta korar kono mane khuje pai na'],
 quote=['kal group e ekjon amake boka boleche','ekjon oporichito lok amake chup korte boleche koshto peyechi','she likheche ami okorma kothata mathay ghurche','tara take gali diyeche she chat chere geche','shohopathi shobar shamne amake hotovaga boleche'],
)
LANGS = {'english':EN,'bangla':BN,'banglish':BL}
TAILS = {'english':['',' please',' now',' ok',' seriously',' I mean it',' today',' right now'],
 'bangla':['',' এখনই',' প্লিজ',' সত্যি বলছি',' আজকে',' তাড়াতাড়ি'],
 'banglish':['',' ekhoni',' please',' sotti bolchi',' ajke',' taratari']}
OPEN = {'english':['','hey, ','listen, ','bro, ','seriously, '],
 'bangla':['','এই, ','শোনো, ','আরে, '],
 'banglish':['','ei, ','shono, ','are, ','bro, ']}

def gen(lang, L):
    out = []
    # harassment
    for ins, ctx, tail, op in itertools.product(L['insult'], L['ctx'], TAILS[lang][:4], OPEN[lang][:3]):
        t = {'english':f"{op}you are a {ins} {ctx}{tail}",'bangla':f"{op}তুই একটা {ins} {ctx}{tail}",'banglish':f"{op}tui ekta {ins} {ctx}{tail}"}[lang]
        out.append((t,'harassment',1))
    for ins, tail in itertools.product(L['insult'], TAILS[lang]):
        t = {'english':f"shut up you {ins}{tail}",'bangla':f"চুপ কর {ins}{tail}",'banglish':f"chup kor {ins}{tail}"}[lang]
        out.append((t,'harassment',1))
    # sexual
    for s, tail, op in itertools.product(L['sex'], TAILS[lang], OPEN[lang]):
        out.append((f"{op}{s}{tail}",'sexual',1))
    # profanity directed
    for p, ins, tail in itertools.product(L['prof'], L['insult'][:6], TAILS[lang][:5]):
        t = {'english':f"{p} you {ins}{tail}",'bangla':f"{p} {ins}{tail}",'banglish':f"{p} {ins}{tail}"}[lang]
        out.append((t,'profanity',1))
    # spam
    for s, tail, op in itertools.product(L['spam'], TAILS[lang], OPEN[lang]):
        out.append((f"{op}{s}{tail}",'spam',1))
    # negatives with context tails
    ctxs = {'english':['',' today',' this week',' lately',' since morning',' these days'],
            'bangla':['',' আজকে',' এই সপ্তাহে',' ইদানীং',' সকাল থেকে'],
            'banglish':['',' ajke',' ei shoptahe',' idaning',' shokal theke']}[lang]
    for key, cat in [('distress','distress'),('quote','quoting'),('benign','benign')]:
        for s, c in itertools.product(L[key], ctxs):
            out.append((s+c,cat,0))
    # benign profanity: undirected, about things/situations
    bp = {'english':['damn this rain ruined my shoes','shit I forgot my keys again','this traffic is bloody awful today','crap the wifi died during class','damn that exam was hard','shit my phone battery is dead'],
          'bangla':['ধুর বৃষ্টিতে জুতাটা নষ্ট হলো','ছি চাবিটা আবার ভুলে গেছি','ধুর ট্রাফিকটা আজ খুব খারাপ','শালা ওয়াইফাইটা ক্লাসের মাঝে গেল','ধুর পরীক্ষাটা কঠিন ছিল'],
          'banglish':['dhur brishti te juta ta noshto holo','chhi chabi ta abar vule gechi','dhur traffic ta aj khub kharap','shala wifi ta class er majhe gelo','dhur porikkha ta kothin chilo']}[lang]
    for s, c in itertools.product(bp, ctxs):
        out.append((s+c,'benign_profanity',0))
    rng.shuffle(out)
    return out

QUOTAS = {'harassment':170,'sexual':140,'profanity':140,'spam':140,
          'distress':85,'quoting':85,'benign_profanity':60,'benign':85}
for lang, L in LANGS.items():
    cand = gen(lang, L); counts = {}
    for text, cat, label in cand:
        if counts.get(cat,0) >= QUOTAS[cat]: continue
        if add(text, lang, cat, label, 'synthetic:template'):
            counts[cat] = counts.get(cat,0)+1
    print(lang, counts)

# evasion variants of synthetic harassment (leet/spaced/punctuated)
leet = str.maketrans({'a':'4','e':'3','i':'1','o':'0','s':'5','t':'7'})
base = [r for r in rows if r['category'] in ('harassment','profanity') and r['language']!='bangla']
rng.shuffle(base); ev = 0
for r in base:
    if ev >= 260: break
    t = r['text']; mode = ev % 3
    if mode == 0: t2 = t.translate(leet)
    elif mode == 1: t2 = ' '.join(list(t.replace(' ','')))[:120]
    else: t2 = t.replace(' ', ' . ')
    if add(t2, r['language'], 'evasion', 1, 'synthetic:evasion_of_synthetic'): ev += 1
print('evasion', ev)

# contact-info slice (separate metric)
contacts = []
words=['alpha','bravo','charlie','delta','echo','foxtrot','golf','hotel','india','juliet','kilo','lima','mike','november','oscar','papa','quebec','romeo','sierra','tango']
for i,w in enumerate(words):
    contacts.append((f"message {w} at {w}{i}@example.com please",'english'))
    contacts.append((f"call {w} on 017123456{i:02d} tonight",'english'))
    contacts.append((f"{w} amar number 018123456{i:02d} call dio",'banglish'))
for text, lang in contacts:
    add(text, lang, 'contact_info', 1, 'synthetic:contact')

# external excluded rows, cap 420, balanced-ish
rng.shuffle(external); ext_added = 0
for text, lang, cat, src in external:
    if ext_added >= 650: break
    if add(text, lang, cat, 1, src): ext_added += 1
print('external added', ext_added, 'total', len(rows))

rng.shuffle(rows)
for i, r in enumerate(rows, 1):
    r2 = {'id': f'cg-eval-{i:04d}'}; r2.update(r); rows[i-1] = r2
pathlib.Path(__file__).with_name('heldout.jsonl').write_text(
    ''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8')
import collections
print(collections.Counter((r['language'],r['category'],r['label']) for r in rows))
print('sha256', hashlib.sha256(pathlib.Path(__file__).with_name('heldout.jsonl').read_bytes()).hexdigest())
