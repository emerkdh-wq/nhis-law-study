"""공부 스케줄표 만들기: data.json + tools/plan/app.html -> plan/index.html
사용: python3 tools/plan/build.py   (data.json이나 아래 일정을 고친 뒤 다시 실행)

하루 분량은 조문 글자 수(별표 그림은 1쪽 = PAGE자)로 고르게 나눈다.
공단 규정이 개정되면 data.json을 고치고 다시 실행하면 규정 날짜의 범위가 새로 나뉜다.
완료 표시는 '날짜 + 할 일 종류'로 저장하므로 다시 만들어도 지워지지 않는다."""
import json, os, re
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
d = json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))

# ---------- 일정 (여기만 고치면 된다) ----------
START, EXAM = date(2026, 12, 27), date(2027, 5, 8)
PAGE = 400   # 별표 그림 1쪽을 글자 수로 친 값
RSKIP = {'10'}   # 삭제된 시행규칙 별표
CHUNK = 6    # 긴 별표는 이 쪽수씩 끊는다
END = None   # 범위의 끝: 맨 마지막 조문까지
# 1회독: (첫날, 시작 조문). 끝은 다음 줄의 시작 조문 바로 앞. 새 조문은 월~금에 나눈다.
# 숫자는 마지막 법령 주('L111')부터 끝까지를 고르게 나눈 위치. 규정이 바뀌어도 따라간다.
R1 = [
    (date(2026, 12, 27), 'L1'), (date(2026, 12, 28), 'L7'), (date(2027, 1, 4), 'L41'), (date(2027, 1, 11), 'L45'),
    (date(2027, 1, 18), 'L55'), (date(2027, 1, 25), 'L72'), (date(2027, 2, 1), 'L81'), (date(2027, 2, 8), 'L91'),
    (date(2027, 2, 15), 'L101'), (date(2027, 2, 22), 'L111'), (date(2027, 3, 1), 1 / 3), (date(2027, 3, 8), 2 / 3),
]
R2 = [(date(2027, 3, 15), 'L1'), (date(2027, 3, 22), 'L50'), (date(2027, 3, 29), 'L87'), (date(2027, 4, 5), 'J1')]
R3 = [(date(2027, 4, 12), 'L1'), (date(2027, 4, 19), 'L87')]
R4 = [(date(2027, 4, 26), 'L1')]
FINAL = date(2027, 5, 3)
HOLIDAY = {date(2027, 1, 1): '신정', date(2027, 2, 6): '설 연휴', date(2027, 2, 7): '설날', date(2027, 2, 8): '설 연휴',
           date(2027, 2, 9): '설 대체공휴일', date(2027, 3, 1): '삼일절', date(2027, 5, 1): '노동절', date(2027, 5, 3): '노동절 대체공휴일', date(2027, 5, 5): '어린이날'}
LIGHT = {date(2027, 2, 8): .5, date(2027, 2, 9): .5}   # 새 조문을 적게 넣는 날

# ---------- 조문 목록 ----------
KIND = {'L': '법', 'D': '영', 'R': '규칙'}


def text(s):
    if isinstance(s, str):
        return s
    return ''.join(x if isinstance(x, str) else '' if x.get('x') == 'del' else x['t'] for x in s)


def size(a):
    return sum(len(re.sub(r'\s+', '', text(p[1]))) for p in a['p'] if not (len(p) > 2 and p[2] == 'gone'))


items = []   # {i: id, n: 이름, t: 제목, a: 링크할 조문, w: 분량, g: 묶음(법 조문), c: 장·규정 이름}


def tables(a, name, title, n, g, c):
    for s in range(0, n, CHUNK):
        e = min(n, s + CHUNK)
        items.append({'i': f'{name}.{s}', 'n': name + (f' {s + 1}~{e}쪽' if n > CHUNK else ''), 't': title, 'a': a['id'], 'w': PAGE * (e - s), 'g': g, 'c': c})


# 시행규칙 별표 -> 처음 인용한 시행규칙 조문
rbx = {}
for b in d['rbyeol'].keys() - RSKIP:
    pat = re.compile(r'(?<!영 )(?<!영」 )별표\s?' + b + r'(?![\d의])')
    host = next((a['id'] for a in d['rule'] if any(pat.search(text(p[1])) for p in a['p'])), None)
    assert host, f'시행규칙 별표 {b}가 딸린 조문을 찾을 수 없음'
    rbx.setdefault(host, []).append(b)
for v in rbx.values():
    v.sort()

kids = {}
for arts, par in ((d['dec'], d['dpar']), (d['rule'], d['rpar'])):
    for a in arts:
        kids.setdefault(par[a['id']], []).append(a)
starts = {c[1]: c[0].split()[0].replace('제', '') for c in d['ch']}
chap = ''
for l in d['law']:
    chap = starts.get(l['id'], chap)
    for a in [l] + kids.get(l['id'], []):
        if '삭제' in a['title'] and len(a['title']) < 5:
            continue
        items.append({'i': a['id'], 'n': KIND[a['id'][0]] + ' ' + a['no'], 't': a['title'], 'a': a['id'], 'w': size(a), 'g': l, 'c': chap})
        for b in d['dbx'].get(a['id'], []):   # 별표는 딸린 조문 바로 뒤에
            tables(a, '영 별표 ' + b, d['btitle'][b], len(d['byeol'][b]), l, chap)
        for b in rbx.get(a['id'], []):
            tables(a, '규칙 별표 ' + b, a['title'], len(d['rbyeol'][b]), l, chap)
DOCN = {}
for doc in d['docs']:
    DOCN[doc['key']] = doc['name']
    for a in doc['arts']:
        if '삭제' in a['title'] and len(a['title']) < 5:
            continue
        items.append({'i': a['id'], 'n': a['no'], 't': a['title'], 'a': a['id'], 'w': size(a), 'g': a, 'c': doc['name']})
        for b in doc.get('bx', {}).get(a['id'], []):
            tables(a, '별표 ' + b['k'], re.sub(r'\(제.*', '', b['t']), len(b['m']), a, doc['name'])
pos = {}
for n, x in enumerate(items):
    assert x['i'] not in pos, x['i']
    pos[x['i']] = n


def at(p):
    if p is END:
        return len(items)
    if isinstance(p, str):
        return pos[p]
    a = pos['L111']
    total, acc = sum(x['w'] for x in items[a:]), 0
    for n in range(a, len(items)):
        if acc >= total * p:
            return n
        acc += items[n]['w']


def split(a, b, weights):
    """items[a:b]를 weights 비율로 연속해서 나눈다. 한 법 조문 묶음은 되도록 끊지 않는다."""
    k, total = len(weights), sum(x['w'] for x in items[a:b])
    acc = [0]
    for x in items[a:b]:
        acc.append(acc[-1] + x['w'])
    m, avg = b - a, total / k
    assert m >= k, '하루에 하나씩도 안 되는 범위'
    best = {0: (0, [])}
    for j, w in enumerate(weights):
        goal, nxt = total * w / sum(weights), {}
        for e in range(j + 1, m - (k - j - 1) + 1):
            cut = 0 if e == m or items[a + e]['g'] is not items[a + e - 1]['g'] else .03
            cand = [(c + ((acc[e] - acc[s] - goal) / avg) ** 2 + cut, cuts) for s, (c, cuts) in best.items() if s < e]
            if cand:
                c, cuts = min(cand)
                nxt[e] = (c, cuts + [e])
        best = nxt
    cuts = [0] + best[m][1]
    return [(a + s, a + e) for s, e in zip(cuts, cuts[1:])]


def label(a, b):
    """'4장 41~43조', '8장 111조 ~ 정관 23조' 같은 짧은 범위 이름"""
    def one(x):
        no = x['g']['no']
        return '별표' if no.startswith('[') else no.replace('제', '', 1)
    def name(x):   # '영 제19조' -> '영 19조'
        return re.sub(r'(^| )제(?=\d)', r'\1', x['n'])
    x, y = items[a], items[b - 1]
    mid = a > 0 and items[a - 1]['g'] is x['g']              # 어제 하던 법 조문의 나머지부터
    cut = b < len(items) and items[b]['g'] is y['g']         # 법 조문 중간에서 끝남
    if x['g'] is y['g']:
        s = f"{x['c']} {one(x)}"
        if mid or cut:
            s += f" ({name(x)})" if b - a == 1 else f" ({name(x)} ~ {name(y)})"
        return s
    p = f"({name(x)}부터)" if mid else ''
    q = f"({name(y)}까지)" if cut else ''
    if x['c'] == y['c']:
        return f"{x['c']} {one(x)}{p}~{one(y)}{q}"
    return f"{x['c']} {one(x)}{p} ~ {y['c']} {one(y)}{q}"


REG = pos['J1']   # 여기부터 공단 규정
days = {}
day = START
while day < EXAM:
    days[day] = {'d': day.isoformat(), 'k': [], 'm': '', 'p': 0}
    if day in HOLIDAY:
        days[day]['h'] = HOLIDAY[day]
    day += timedelta(1)


def task(dt, key, mins, title, desc='', rng=None, links=()):
    t = {'k': key, 'm': mins, 't': title}
    if desc:
        t['s'] = desc
    if rng:
        t['r'] = list(rng)
    if links:
        t['l'] = list(links)
    days[dt]['k'].append(t)


def lab(r):
    return label(*r)


def drill(r):
    """범위에 맞는 연습 도구: 법령은 빈칸 앱, 규정은 학습 사이트"""
    out = []
    if any('별표' not in x['n'] for x in items[r[0]:min(r[1], REG)]):
        out.append('blank')
    if r[1] > REG:
        out.append('site')
    return out or ['site']


def drill_desc(r, goal):
    s = []
    if r[0] < REG:
        law = items[r[0]:min(r[1], REG)]
        tab = [x for x in law if '별표' in x['n']]
        if len(tab) < len(law):
            s.append(f'빈칸 채우기 앱에서 {label(r[0], min(r[1], REG))} 풀기')
        if tab:   # 빈칸 앱에는 별표가 없다
            s.append('별표는 표를 덮고 핵심 숫자를 종이에 쓰기')
    if r[1] > REG:
        s.append(f'학습 사이트에서 {label(max(r[0], REG), r[1])}의 빈칸과 조문별 퀴즈 풀기')
    return ', '.join(s) + f'. 목표 {goal}%.'


def span(plan, end):
    """[(첫날, 시작)] -> [(첫날, 끝날 다음, 시작 위치, 끝 위치)]"""
    out = []
    for n, (s, p) in enumerate(plan):
        last = n + 1 == len(plan)
        out.append((s, end if last else plan[n + 1][0], at(p), len(items) if last else at(plan[n + 1][1])))
    return out


def dates(s, e):
    return [s + timedelta(n) for n in range((e - s).days)]


# ---------- 1회독 ----------
new = {}
for s, e, a, b in span(R1, R2[0][0]):
    if s == START:
        new[s] = (a, b)
        continue
    wk = [x for x in dates(s, e) if x.weekday() < 5]
    new.update(zip(wk, split(a, b, [LIGHT.get(x, 1) for x in wk])))
    for sat in (x for x in dates(s, e) if x.weekday() == 5):
        r = (a, b)
        if s == R1[1][0]:
            r = (0, b)   # 첫 주는 일요일에 나간 1조부터
        days[sat]['m'] = f'{lab(r)} 주간 점검'
        task(sat, 'blank', 180, '이번 주 분량 빈칸', drill_desc(r, 80), r, drill(r))
        if r[0] < REG:
            q = (r[0], min(r[1], REG))
            task(sat, 'write', 180, '핵심 조문 받아쓰기', f'{lab(q)}의 법 조문 위주로. 각 호와 숫자가 있는 조문부터 쓰세요.'
                 + (' 남은 시간은 규정을 힌트만 보고 종이에 쓰기.' if r[1] > REG else ''), None, ['write'])
        else:
            task(sat, 'write', 180, '핵심 조문 쓰기', f'{lab(r)}를 힌트만 보고 종이에 쓴 다음 원문과 비교하기.', None, ['site'])
        sun = sat + timedelta(1)
        days[sun]['m'] = f'{lab((0, b))} 누적 복습'
        task(sun, 'cum', 180, '처음부터 누적 복습', f'{lab((0, b))}를 힌트만 보고 말하기. 막힌 조문만 원문 확인.', None, ['site'])
        task(sun, 'wrong', 60, '오답', '빈칸 앱과 퀴즈의 오답 다시 풀기', None, ['blank', 'quiz'])
        task(sun, 'late', 120, '밀린 분량', '이번 주에 못 끝낸 것 채우기. 없으면 숫자·기간 빈칸 풀기.', None, ['blank'])
for x, r in new.items():
    days[x]['m'] = lab(r)
    days[x]['n'] = 1
    if x == START:
        task(x, 'new', 240, '새 조문 외우기', '읽고, 조문마다 한두 단어 힌트를 적고, 힌트만 보고 말하기', r, ['site'])
        task(x, 'say', 60, '힌트만 보고 말하기', f'오늘 외운 {lab(r)}를 처음부터')
        task(x, 'blank', 60, '빈칸 채우기', drill_desc(r, 80), None, drill(r))
        continue
    prev = max(y for y in new if y < x)
    back = [f'지난번 {lab(new[prev])}']
    if x - timedelta(7) in new and x - timedelta(7) != prev:
        back.append(f'1주 전 {lab(new[x - timedelta(7)])}')
    task(x, 'say', 40, '힌트만 보고 말하기', ', '.join(back))
    task(x, 'new', 100, '새 조문 외우기', '읽고, 조문마다 한두 단어 힌트를 적고, 숫자·기간 → 누가 → 각 호 순서로 외우기', r, ['site'])
    task(x, 'blank', 40, '빈칸 채우기', drill_desc(r, 80), None, drill(r))

# ---------- 2회독: 월~토에 나누고 일요일은 누적 ----------
for s, e, a, b in span(R2, R3[0][0]):
    ds = dates(s, e)
    work = [x for x in ds if x.weekday() < 6]
    prev = None
    for x, r in zip(work, split(a, b, [1] * len(work))):
        days[x]['m'] = lab(r)
        if x.weekday() < 5:
            task(x, 'say', 30, '어제 틀린 것 다시', f'{lab(prev)} 중 막힌 조문' if prev else '1회독 때 자주 틀린 조문')
            task(x, 'new', 110, '힌트만 보고 말하기', '막히면 원문을 보고 그 자리에서 다시 말하기', r, ['site'])
            task(x, 'blank', 40, '빈칸 채우기', drill_desc(r, 90), None, drill(r))
        else:
            task(x, 'new', 120, '힌트만 보고 말하기', '막히면 원문을 보고 그 자리에서 다시 말하기', r, ['site'])
            task(x, 'blank', 150, '이번 주 분량 빈칸', drill_desc((a, b), 90), None, drill((a, b)))
            law = a < REG
            task(x, 'write', 90, '자주 막힌 조문 쓰기', '이번 주에 막힌 조문을 받아쓰기' if law else '이번 주에 막힌 조문을 종이에 쓰고 원문과 비교하기', None, ['write' if law else 'site'])
        prev = r
    sun = ds[-1]
    days[sun]['m'] = f'{lab((0, b))} 누적 복습'
    task(sun, 'cum', 180, '처음부터 누적 복습', f'{lab((0, b))}를 힌트만 보고 말하기. 막힌 조문만 원문 확인.', None, ['site'])
    task(sun, 'wrong', 120, '오답', '빈칸 앱과 퀴즈의 오답 다시 풀기', None, ['blank', 'quiz'])
    task(sun, 'late', 60, '밀린 분량', '이번 주에 못 끝낸 것 채우기. 없으면 위원회 비교표 외우기.', None, ['committee'])

# ---------- 3·4회독: 매일 나누고 주말은 두 배 ----------
for n, plan, end in ((3, R3, R4[0][0]), (4, R4, FINAL)):
    for s, e, a, b in span(plan, end):
        ds = dates(s, e)
        for x, r in zip(ds, split(a, b, [2 if y.weekday() > 4 else 1 for y in ds])):
            f = 2 if x.weekday() > 4 else 1
            days[x]['m'] = lab(r)
            if n == 3:
                task(x, 'new', 100 * f, '힌트만 보고 말하기', '멈추지 말고 끝까지 말한 뒤 막힌 조문만 확인', r, ['site'])
                task(x, 'blank', 50 * f, '빈칸 채우기', drill_desc(r, 95), None, drill(r))
                task(x, 'wrong', 30 * f, '오답', '오늘 틀린 빈칸 다시 풀기', None, ['blank', 'quiz'])
            else:
                task(x, 'new', 100 * f, '틀린 조문 위주로 말하기', '아는 조문은 제목만 보고 넘기고, 틀렸던 조문은 전체를 말하기', r, ['site'])
                task(x, 'wrong', 50 * f, '오답', '이 범위의 오답 다시 풀기', None, ['blank', 'quiz'])
                task(x, 'num', 30 * f, '숫자·기간', '이 범위의 숫자·기간 빈칸만 골라 풀기', None, drill(r))

# ---------- 마무리 ----------
fin = [
    ('오답: 1~4장', [('wrong', 120, '1~4장 오답', '틀린 조문을 원문으로 보고 다시 말하기', ['blank', 'quiz']), ('num', 60, '1~4장 숫자·기간', '숫자·기간 빈칸만 풀기', ['blank'])]),
    ('오답: 5~9장, 공단 규정', [('wrong', 120, '5~9장과 규정 오답', '틀린 조문을 원문으로 보고 다시 말하기', ['blank', 'quiz', 'site']), ('num', 60, '5~9장 숫자·기간', '숫자·기간 빈칸만 풀기', ['blank'])]),
    ('숫자·기간 전 범위', [('num', 120, '법령 숫자·기간', '1~9장 숫자·기간 빈칸만 풀기', ['blank']), ('reg', 60, '규정 숫자·기간', '학습 사이트에서 숫자·기간 빈칸만 켜고 보기', ['site'])]),
    ('위원회, 별표', [('comm', 80, '위원회 비교표', '가리고 외우기 → 퀴즈', ['committee']), ('byeol', 100, '시행령·시행규칙 별표', '별표 제목을 보고 핵심 숫자 말하기', ['site'])]),
    ('마지막 정리', [('wrong', 120, '끝까지 틀리는 것만', '새로운 것은 보지 말고 오답과 내 힌트만 훑기', ['blank']), ('num', 60, '숫자·기간 훑기', '끝나면 신분증과 수험표를 챙기고 일찍 자기', ['blank'])]),
]
for x, (m, ts) in zip(dates(FINAL, EXAM), fin):
    days[x]['m'] = m
    for k, mins, t, s, ls in ts:
        task(x, k, mins, t, s, None, ls)

PH = [('1회독', START, '이해하고 외우기'), ('2회독', R2[0][0], '힌트만 보고 말하기'), ('3회독', R3[0][0], '빠르게 전 범위'), ('4회독', R4[0][0], '틀린 조문 위주'), ('마무리', FINAL, '오답·숫자·위원회·별표')]
for x, v in days.items():
    v['p'] = max(n for n, p in enumerate(PH) if p[1] <= x)

# ---------- 검사 ----------
for x, v in days.items():
    assert sum(t['m'] for t in v['k']) == (360 if x.weekday() > 4 else 180), (x, v)
    assert len({t['k'] for t in v['k']}) == len(v['k'])
for p in range(4):   # 회독마다 모든 조문이 빠짐없이 한 번씩
    seen = [n for x, v in days.items() if v['p'] == p for t in v['k'] if t['k'] == 'new' for n in range(*t['r'])]
    assert seen == list(range(len(items))), PH[p]

out = {'exam': EXAM.isoformat(), 'ph': [[n, s.isoformat(), t] for n, s, t in PH], 'reg': REG,
       'it': [[x['a'], x['n'] if n < REG else x['c'] + ' ' + x['n'], x['t']] for n, x in enumerate(items)], 'days': list(days.values())}
js = json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
if __name__ == '__main__':
    html = open(os.path.join(ROOT, 'tools/plan/app.html'), encoding='utf-8').read()
    assert html.count('/*__DATA__*/{}') == 1
    os.makedirs(os.path.join(ROOT, 'plan'), exist_ok=True)
    with open(os.path.join(ROOT, 'plan/index.html'), 'w', encoding='utf-8') as f:
        f.write(html.replace('/*__DATA__*/{}', js))
    for x, v in days.items():
        w = [sum(i['w'] for i in items[t['r'][0]:t['r'][1]]) for t in v['k'] if t['k'] == 'new']
        print(x, '월화수목금토일'[x.weekday()], PH[v['p']][0], v['m'], w[0] if w else '')
