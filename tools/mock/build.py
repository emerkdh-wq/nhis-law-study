# 모의고사 DSL(q/N.txt) → 조문 대조 검증 → questions.json
# 사용: python3 build.py chs.json > questions.json   (문제점은 stderr)
import json,re,sys,os
C=json.load(open(sys.argv[1]))
ART={a['i']:(a,ci) for ci,c in enumerate(C) for a in c['a']}
errs=[]
MK=re.compile(r'^\s*([①-⑳㉑-㉟]|\d+(?:의\d+)?\.|[가-하](?:의\d+)?\.|\d+\))\s*')
CIR='①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳㉑㉒㉓㉔㉕'
SP=[('감사는상임','감사는 상임'),('그급여','그 급여'),('인정을취소','인정을 취소'),('보수가확인','보수가 확인'),('가액 (價額)','가액(價額)'),('한고지','한 고지'),('때에는일반','때에는 일반'),('위반하여선별','위반하여 선별'),('이용하거나활용','이용하거나 활용'),('영수증을내주','영수증을 내주'),('및보건소','및 보건소'),('탈루 (脫漏)','탈루(脫漏)'),('정하는서식','정하는 서식'),('의결 한다','의결한다'),('승인 한다','승인한다'),('부교수이상','부교수 이상'),('공표대상자를재심의','공표대상자를 재심의'),('넣어기도를','넣어 기도를'),('의건전한','의 건전한'),('제41조제 4항','제41조제4항'),('같다.제1항','같다. 제1항'),('(이하이 ','(이하 이 '),('제54조 제3호','제54조제3호'),('갖춘지역','갖춘 지역')]
def sp(t):
    for a,b in SP: t=t.replace(a,b)
    return t
def nice(t): return re.sub(r'\s*\(이하 [^()]*?한다\)','',t)
def strip(p): return sp(MK.sub('',p).strip())
def label(ref):
    i,k=ref.rsplit('.',1); a=ART[i][0]; h=ho=mok=''
    for p in a['p'][:int(k)+1]:
        m=MK.match(p)
        if not m: h=ho=mok='' if p is a['p'][0] else h; continue
        s=m.group(1)
        if s[0] in CIR: h='제%d항'%(CIR.index(s[0])+1); ho=mok=''
        elif s[0].isdigit() and s.endswith('.'):
            n=s[:-1].split('의'); ho='제%s호'%n[0]+('의'+n[1] if len(n)>1 else ''); mok=''
        elif s.endswith('.'): mok=s[:-1]+'목'
    return a['n']+h+ho+mok
def para(ref):
    i,k=ref.rsplit('.',1); return strip(ART[i][0]['p'][int(k)])
def chk(ref,w):
    try: para(ref); return True
    except Exception: errs.append((w,'참조 없음 '+ref)); return False
PT=[('을','를'),('이','가'),('은','는'),('과','와')]
def josa(a,b,r):
    # 바꾼 말의 받침에 맞춰 뒤 조사까지 편집에 포함
    if not ('가'<=b[-1]<='힣' and '가'<=a[-1]<='힣'): return a,b
    j=(ord(b[-1])-0xac00)%28
    if r.startswith('으로') and j in(0,8): return a+'으로',b+'로'
    if r.startswith('로 ') and j not in(0,8): return a+'로',b+'으로'
    m=re.match(r'([을를이가은는과와])(?=\s|$)',r)
    for x,y in PT:
        if m and m.group(1) in(x,y):
            w=x if j else y
            if w!=m.group(1): return a+m.group(1),b+w
    return a,b
def item(line,w):
    ok=line[0]=='O'; body=line[2:].lstrip(); why=''
    if ' # ' in body: body,why=[s.strip() for s in body.split(' # ',1)]
    pre=suf='';edits=[];clean=[];sl=None;text=None
    if body.startswith('='):
        m=re.match(r'^=(.*) @(\S+?)(\|.*)?$',body)
        if not m: errs.append((w,'형식 '+body)); return None
        text,ref,rest=m.group(1).strip(),m.group(2),m.group(3) or ''
        fs=rest[1:].split('|') if rest else []
    else:
        fs=body.split('|'); ref=fs.pop(0).strip()
    if not chk(ref,w): return None
    src=para(ref)
    for f in fs:
        if not f or f in('&','+'): continue
        if f[0]=='+' : pre=f[1:]
        elif f[0]=='&': suf=f[1:]
        elif f[0]=='[' and f.rstrip().endswith(']') : sl=f.rstrip()[1:-1] if f.endswith(']') else f[1:-1]
        elif '=>' in f:
            a,b=f.split('=>',1)
            if a.startswith('~'): clean.append((a[1:],b))
            elif b=='' : clean.append((a,b))
            elif a==b: pass
            else: edits.append((a,b))
        else: errs.append((w,'모르는 필드 '+f))
    t=text if text is not None else src
    if sl:
        if '..' in sl:
            a,b=sl.split('..',1); i=t.find(a); j=t.find(b,i) if i>=0 else -1
            if i<0 or j<0: errs.append((w,f'잘라쓰기 실패 {ref} [{sl}] :: {t}')); return None
            t=t[i:j+len(b)]
        else:
            if sl not in t: errs.append((w,f'잘라쓰기 실패 {ref} [{sl}] :: {t}')); return None
            t=sl
    t=pre+t
    for a,b in clean:
        if a not in t: errs.append((w,f'정리 구절 없음 {ref} "{a}" :: {t}')); continue
        t=t.replace(a,b,1)
    t=sp(re.sub(r'\s+',' ',t+suf).strip())
    if len(edits)>1: errs.append((w,f'편집 {len(edits)}개 {ref} '+' / '.join(a+'=>'+b for a,b in edits)+' :: '+t))
    d=dict(r=label(ref),k=ref,ok=ok,o=nice(t))
    if src.replace(' ','')!=t.replace(' ',''): d['s']=src
    if why: d['y']=why
    if edits:
        a,b=edits[-1]
        if t.count(a): a,b=josa(a,b,t[t.index(a)+len(a):])
        if t.count(a)==0: errs.append((w,f'편집 구절 없음 {ref} "{a}" :: {t}')); return d
        if t.count(a)>1: errs.append((w,f'편집 구절 중복 {ref} "{a}" :: {t}'))
        i=t.index(a); hd,tl=nice(t[:i]),nice(t[i+len(a):]); t=hd+a+tl; d['o']=t; i=len(hd); d['x']=t[:i]+b+t[i+len(a):]; d['a']=a; d['b']=b; d['i']=i
    return d
def parse(n):
    qs=[];q=None
    for ln,l in enumerate(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'q',f'{n}.txt'),encoding='utf8'),1):
        l=sp(l.rstrip('\n')); w=f'{n}:{ln}'
        if not l.strip(): continue
        if l[0]=='@':
            m=re.match(r'^@(\w)\s+(.*?)(?:\s+%(.+))?$',l)
            t,b,tag=m.groups(); q=dict(t=t,q=b,w=w); qs.append(q)
            if t in 'nc1':
                p,rest=b.split(' ',1); assert p in('옳은','틀린'),l; q['p']=p; q['q']=rest
            if tag: q['g']=tag.split()
        elif l[0]=='>': q.setdefault('bx',[]).append(l[1:].strip())
        elif l[:2] in('O ','X '):
            d=item(l,w)
            if d: q.setdefault('it',[]).append(d)
        elif l[0]=='=':
            a,b=l[1:].split(';'); q['a']=a.strip(); q['w4']=b.split('^')[0].split()
            if '^' in b: q['rf']=b.split('^')[1].split()
        elif l[0] in'*-': q.setdefault('op',[]).append([l[1:].strip(),1 if l[0]=='*' else 0])
        elif l[0]=='^': q['rf']=l[1:].split()
        elif l[0]=='!': q['e']=l[1:].strip()
        else: errs.append((w,'모르는 줄 '+l))
    for q in qs:
        w=q['w']; it=q.get('it',[])
        if 'rf' in q:
            bad=[r for r in q['rf'] if not chk(r,w)]
            if not bad: q['rf']=[label(r) for r in q['rf']]
        if q['t'] in'ncl1':
            if not it: errs.append((w,'항목 없음'))
            nx=sum(1 for d in it if not d['ok'])
            for d in it:
                if q['t']!='l' and not d['ok'] and 'x' not in d: errs.append((w,'X인데 편집 없음 '+d['k']+d['o'][:30]))
        if q['t']=='1':
            want=nx if q['p']=='틀린' else len(it)-nx
            if len(it)!=4 or want!=1: errs.append((w,f'@1 구성 {len(it)}개 정답 {want}개'))
        if q['t']=='c' and not 3<=len(it)<=6: errs.append((w,'@c 항목수'))
        if q['t'] in'nl' and not 4<=len(it)<=10: errs.append((w,f'항목수 {len(it)}'))
        if q['t']=='s':
            m=re.search(r'=\s*([\d.,만원]+)',q.get('e',''))
            if not m or m.group(1)!=q['a'] or len(set(q['w4']+[q['a']]))!=4: errs.append((w,'합 확인'))
            m=re.match(r'([\d\s+.,만원㉠-㉥]+)=',q.get('e',''))
            if not m or abs(eval(re.sub('[,만원㉠-㉥]','',m.group(1)))-float(re.sub('[,만원]','',q['a'])))>1e-9: errs.append((w,'합 계산 '+q.get('e','')))
        if q['t']=='m' and (len(q['op'])!=4 or sum(o[1] for o in q['op'])!=1): errs.append((w,'@m 보기'))
    return qs
if __name__=='__main__':
    out=[dict(n=C[i]['n'],q=parse(i+1)) for i in range(9)]
    for w,e in errs: print(w,e,file=sys.stderr)
    print([len(c['q']) for c in out],len(errs),file=sys.stderr)
    json.dump(out,sys.stdout,ensure_ascii=False)
