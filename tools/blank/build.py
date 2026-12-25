"""빈칸 채우기 페이지 만들기: data.json + tools/blank/app.html -> blank/index.html
사용: python3 tools/blank/build.py   (data.json을 고친 뒤 다시 실행)"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
d = json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))


def text(s):
    """개정 후 현행문: 삭제(del)는 빼고 신설(ins)은 넣는다"""
    if isinstance(s, str):
        return s
    return ''.join(x if isinstance(x, str) else '' if x.get('x') == 'del' else x['t'] for x in s)


def paras(a):
    out = []
    for p in a['p']:
        if len(p) > 2 and p[2] == 'gone':
            continue
        t = re.sub(r'\s+', ' ', text(p[1])).strip()
        if not t or (len(t) < 30 and re.search(r'삭제\s*(<[^>]*>)?$', t)):
            continue
        out.append([p[0], t])
    return out


law = d['law']
index = {a['id']: i for i, a in enumerate(law)}
starts = {c[1]: i for i, c in enumerate(d['ch'])}
kids = {}
for arts, par in ((d['dec'], d['dpar']), (d['rule'], d['rpar'])):
    for a in arts:
        kids.setdefault(par[a['id']], []).append(a)
assert all(h in index for h in kids), '관련 법 조문을 찾을 수 없는 하위 조문이 있음'

NAME = {'L': '법 ', 'D': '영 ', 'R': '규칙 '}
chapters = [{'n': c[0], 'a': []} for c in d['ch']]
cur = 0
for l in law:
    cur = starts.get(l['id'], cur)
    for a in [l] + kids.get(l['id'], []):  # 법 조문 -> 관련 시행령 -> 관련 시행규칙
        ps = paras(a)
        if ps and a['title'] != '삭제':
            chapters[cur]['a'].append({'i': a['id'], 'n': NAME[a['id'][0]] + a['no'], 't': a['title'], 'p': ps})

data = json.dumps(chapters, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = open(os.path.join(ROOT, 'tools/blank/app.html'), encoding='utf-8').read()
assert html.count('/*__DATA__*/[]') == 1
os.makedirs(os.path.join(ROOT, 'blank'), exist_ok=True)
with open(os.path.join(ROOT, 'blank/index.html'), 'w', encoding='utf-8') as f:
    f.write(html.replace('/*__DATA__*/[]', data))
for c in chapters:
    print(c['n'], len(c['a']))
