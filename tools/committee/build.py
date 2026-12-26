"""위원회 비교표·퀴즈 페이지 만들기: data.json + content.py + app.html -> committee/index.html
사용: python3 tools/committee/build.py   (data.json이나 content.py를 고친 뒤 다시 실행)
근거 원문이 data.json의 현행 조문에 없으면 멈추고 알려 준다."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import content as C

d = json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))
CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩'


def text(s):
    """개정 후 현행문: 삭제(del)는 빼고 신설(ins)은 넣는다"""
    if isinstance(s, str):
        return s
    return ''.join(x if isinstance(x, str) else '' if x.get('x') == 'del' else x['t'] for x in s)


arts = {}
for pre, key in (('법', 'law'), ('영', 'dec'), ('규칙', 'rule')):
    for a in d[key]:
        no = re.sub(r'제(\d+)조', r'\1', a['no'])
        ps = [re.sub(r'\s+', ' ', text(p[1])).strip() for p in a['p'] if not (len(p) > 2 and p[2] == 'gone')]
        arts[pre + no] = {'t': pre + ' ' + a['no'] + ' ' + a['title'], 'p': [p for p in ps if p]}

errors = []


def squash(s):
    return re.sub(r'\s', '', s)


def split_ref(ref):
    m = re.match(r'^((?:법|영|규칙)\d+(?:의\d+)?)([①-⑩]*)$', ref)
    assert m and m[1] in arts, '없는 조문: ' + ref
    return m[1], m[2]


def check(ref, quote):
    key, hangs = split_ref(ref)
    hang, cur = {}, ''
    for p in arts[key]['p']:
        if p[0] in CIRCLED:
            cur = p[0]
        hang[cur] = hang.get(cur, '') + p
    body = ''.join(hang.get(h, '') for h in hangs) if hangs else ''.join(hang.values())
    if squash(quote) not in squash(body):
        errors.append(ref + ': ' + quote)


def check_refs(refs):
    for r in filter(None, re.split(r',\s*', refs)):
        key, hangs = split_ref(r)
        body = ''.join(arts[key]['p'])
        for h in hangs:
            if h not in body:
                errors.append('없는 항: ' + r)
        used.add(key)


used = set()
fields = ['bl'] + [c[0] for c in C.COLS]
for c in C.COMMITTEES:
    for f in fields:
        if c[f][1]:
            refs = re.split(r',\s*', c[f][1])
            quotes = c[f][2] if isinstance(c[f][2], list) else [c[f][2]]
            assert len(refs) == len(quotes), c['k'] + '.' + f + ': 조항과 원문의 개수가 다름'
            for ref, quote in zip(refs, quotes):
                check(ref, quote)
            check_refs(c[f][1])
    check_refs(c['memref'])
check(C.EXEC['ref'], C.EXEC['q'])
for g in C.GROUPS:
    for row in g[2]:
        check_refs(row[2])
for p in C.PAIRS:
    for row in p[3]:
        check_refs(row[3])
seen = set()
for q in C.Q:
    q['id'] = 'h.' + q['ref'] + '.' + q['t'] + '.' + q['q'][:14]
    if q['id'] in seen:  # 앞 14자가 같은 문제는 전체 문장으로 구분
        q['id'] += q['q'][14:]
    seen.add(q['id'])
    check(q['ref'], re.sub(r'\[\[|\]\]', '', q['q']) if q['t'] == 'cz' else q['s'])
    check_refs(q['ref'])
assert len({q['id'] for q in C.Q}) == len(C.Q), '문제 id가 겹침'
if errors:
    sys.exit('조문과 맞지 않는 근거 ' + str(len(errors)) + '건\n' + '\n'.join(errors))

out = {'cols': C.COLS, 'com': C.COMMITTEES, 'exec': C.EXEC, 'groups': C.GROUPS, 'pairs': C.PAIRS, 'q': C.Q,
       'art': {k: arts[k] for k in sorted(used)}}
js = json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = open(os.path.join(HERE, 'app.html'), encoding='utf-8').read()
assert '/*__DATA__*/' in html
os.makedirs(os.path.join(ROOT, 'committee'), exist_ok=True)
open(os.path.join(ROOT, 'committee', 'index.html'), 'w', encoding='utf-8').write(html.replace('/*__DATA__*/', 'const DB=' + js + ';'))
print('위원회', len(C.COMMITTEES), '· 손으로 쓴 문제', len(C.Q), '· 조문', len(used))
