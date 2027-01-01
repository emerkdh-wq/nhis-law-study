# python3 assemble.py questions.json 출력.html
import json,sys,os
h=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'app.html'),encoding='utf8').read()
D=json.load(open(sys.argv[1]))
for c in D:
    for q in c['q']:
        q.pop('w',None)
        for d in q.get('it',[]): d.pop('k',None); d['ok']=int(d['ok'])
        for d in q.get('it',[]): d['ok']=bool(d['ok'])
j=json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
open(sys.argv[2],'w',encoding='utf8').write(h.replace('/*DATA*/[]',j))
