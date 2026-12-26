"""듣기용 읽기 대본: data.json -> 장별 문단 목록
법 조문 -> 관련 시행령(dpar) -> 관련 시행규칙(rpar) 순서, 현행문(del 조각과 gone 문단 제외), 별표와 삭제된 조문 제외."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# index.html의 CAT.num, CAT.deleg와 같은 규칙 (빈칸 퀴즈 기본값)
BLANK = re.compile(
    r'\d+월\s?\d+일|\d+월\s?말일|\d+분의\s?\d+|\d+(?:\.\d+)?\s?(?:천만|백만|만|억|천)?\s?원'
    r'|\d+(?:\.\d+)?\s?(?:년|개월|일|시간|회|명|세|배|퍼센트|%)'
    r'|보건복지부장관이\s?정하여\s?고시하는|보건복지부장관이\s?고시하는|대통령령|보건복지부령|정관')

# '삭제' 또는 '3. 삭제' 처럼 내용이 없는 문단
DELETED = re.compile(r'^(?:[\u2460-\u2473]|\S{1,6}[.)])?\s*삭제\s*(?:<[^>]*>)?\.?$')


def text(s):
    if isinstance(s, str):
        return s
    return ''.join(x if isinstance(x, str) else '' if x.get('x') == 'del' else x['t'] for x in s)


def split_blanks(t):
    """[(글, 빈칸인가)]"""
    out, last = [], 0
    for m in BLANK.finditer(t):
        pre = t[max(0, m.start() - 1):m.start()]
        if m[0][0].isdigit() and (pre == '제' or pre.isdigit()):
            continue
        if m.start() > last:
            out.append((t[last:m.start()], False))
        out.append((m[0], True))
        last = m.end()
    if last < len(t):
        out.append((t[last:], False))
    return out


def speak(t):
    """눈으로 읽는 글 -> 소리로 읽는 글 (index.html normTTS와 같은 규칙)"""
    t = re.sub(r'^(\d+(?:의\d+)?)\.\s', r'\1호, ', t)
    t = re.sub(r'^([가-하])\.\s', r'\1목, ', t)
    t = re.sub(r'^(\d+)\)\s', r'\1, ', t)
    t = re.sub(r'[\u2460-\u2473]', lambda m: f'{ord(m[0]) - 0x245F}항, ', t)
    t = re.sub(r'\([\u4e00-\u9fff\uf900-\ufaff]+\)', '', t)  # 한자 병기
    t = t.replace('[', '(').replace(']', ')')
    t = re.sub(r'\s*:\s*', ', ', t)
    t = re.sub(r'[「」『』“”‘’"]', '', t)
    t = re.sub(r'\s*[ㆍ·]\s*', ', ', t)
    t = re.sub(r'\s*[~∼]\s*', '부터 ', t)
    return re.sub(r'\s+', ' ', t).strip()


def chapters(d=None):
    d = d or json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))
    law = d['law']
    pos = {a['id']: i for i, a in enumerate(law)}
    starts = [pos[c[1]] for c in d['ch']] + [len(law)]
    out = []
    for ci, (name, _) in enumerate(d['ch']):
        items = []

        def article(a, group):
            kind = {'D': '시행령 ', 'R': '시행규칙 '}.get(a['id'][0], '')
            say = f"{kind}{a['no']}, {a['title']}."
            body = []
            for p in a['p']:
                t = re.sub(r'\s+', ' ', text(p[1])).strip()
                if len(p) > 2 and p[2] == 'gone' or not t or DELETED.search(t):
                    continue
                body.append(dict(a=a['id'], g=group, h=0, lv=p[0], seg=split_blanks(t)))
            if not body:
                return
            items.append(dict(a=a['id'], g=group, h=1, lv=0, show=f"{kind}{a['no']} {a['title']}",
                              seg=[(say, False)]))
            items.extend(body)

        for a in law[starts[ci]:starts[ci + 1]]:
            article(a, a['id'])
            for key, par in (('dec', 'dpar'), ('rule', 'rpar')):
                for k in d[key]:
                    if d[par][k['id']] == a['id']:
                        article(k, a['id'])
        out.append(dict(n=ci + 1, name=name, items=items))
    return out
