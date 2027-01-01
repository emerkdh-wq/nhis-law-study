import json, re, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
def txt(s):
    if isinstance(s, str): return s
    return ''.join(x if isinstance(x, str) else ('' if x.get('x') == 'del' else x['t']) for x in s)
L = d['law']; LI = {a['id']: i for i, a in enumerate(L)}
def deleted(a): return a['title'] == '삭제' or not a['p']
starts = {c[1]: i for i, c in enumerate(d['ch'])}
chof = {}; cur = 0
for a in L:
    if a['id'] in starts: cur = starts[a['id']]
    chof[a['id']] = cur
def host(h):
    i = LI[h]
    while deleted(L[i]) and i > 0: i -= 1
    return L[i]['id']
KN = {'L': '법 ', 'D': '영 ', 'R': '규칙 '}
chs = [{'n': c[0], 'a': []} for c in d['ch']]
def add(a, ci):
    ps = []
    for p in a['p']:
        if len(p) > 2 and p[2] == 'gone': continue
        t = re.sub(r'\s+', ' ', txt(p[1])).strip()
        if not t or re.search(r'삭제\s*(<[^>]*>)?$', t) and len(t) < 30: continue
        ps.append(t)
    if ps and a['title'] != '삭제':
        chs[ci]['a'].append({'i': a['id'], 'n': KN[a['id'][0]] + a['no'], 't': a['title'], 'p': ps})
for a in L: add(a, chof[a['id']])
for arts, par in ((d['dec'], d['dpar']), (d['rule'], d['rpar'])):
    for a in arts: add(a, chof[host(par[a['id']])])
json.dump(chs, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
for c in chs: print(c['n'], len(c['a']), sum(len(x['p']) for x in c['a']))
