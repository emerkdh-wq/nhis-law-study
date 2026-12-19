#!/usr/bin/env python3
"""data.json의 별표(byeol=시행령, rbyeol=시행규칙)와 img/*.webp로 epub의 별표 부분을 다시 만든다.
사용: python3 tools/update_epub_byeol.py [epub경로]   (기본: download/nhis-law-3dan-20270101.epub)
- byeol.xhtml 재작성, img/*.jpg 교체, content.opf·nav.xhtml 갱신, 챕터 본문의 '별표 N'에 링크
- 여러 번 실행해도 결과가 같다(이미 링크된 부분은 건드리지 않음)."""
import io,json,re,sys,zipfile,datetime
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
EPUB=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'download'/'nhis-law-3dan-20270101.epub'
D=json.load(open(ROOT/'data.json',encoding='utf-8'))
slug=lambda k:k.replace('의','-')
HEAD='<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="ko" xml:lang="ko"><head><meta charset="utf-8"/><title>%s</title><link rel="stylesheet" href="style.css"/></head><body>'
def jpg(webp):
    im=Image.open(ROOT/webp).convert('L'); b=io.BytesIO(); im.save(b,'JPEG',quality=78,optimize=True); return b.getvalue()
imgs={}   # epub path -> bytes
body=['<h1>별표</h1><p class="l0">시행령(대통령령 제36867호, 2026. 12. 1. 기준)과 시행규칙(보건복지부령 제1202호, 2026. 9. 28. 기준)의 공식 별표 PDF를 페이지 그림으로 넣었습니다.</p><p class="l0"><a href="#sd">시행령 별표</a> · <a href="#sr">시행규칙 별표</a></p>']
nav=[]
for lv,key,title,pre in (('D','byeol','시행령 별표','b'),('R','rbyeol','시행규칙 별표','rb')):
    sid='sd' if lv=='D' else 'sr'
    body.append('<h1 id="%s">%s</h1>'%(sid,title)); nav.append((sid,title,[]))
    for k,ms in D[key].items():
        hid=pre+slug(k); body.append('<h3 id="%s">[%s 별표 %s]</h3>'%(hid,title[:3],k)); nav[-1][2].append((hid,'별표 '+k))
        for m in ms:
            name=Path(m['src']).stem+'.jpg'; imgs['OEBPS/img/'+name]=jpg(m['src'])
            body.append('<p class="l0"><img src="img/%s" alt="%s 별표 %s (%d쪽)"/></p>'%(name,title[:3],k,m['page']))
byeol_xhtml=(HEAD%'별표')+''.join(body)+'</body></html>'

def link_text(seg,lv):
    """텍스트 조각(태그 밖)의 '별표 N'을 링크로. lv: 이 조문이 속한 단(D/R)"""
    def f(m):
        k=m.group(2); pre=seg[max(0,m.start()-14):m.start()]
        if re.search(r'」\s*$',pre): return m.group(0)
        t='D' if re.search(r'영\s*$',pre) else 'R' if re.search(r'규칙\s*$',pre) else lv
        tab=D['byeol'] if t=='D' else D['rbyeol']
        if k not in tab: return m.group(0)
        return '<a href="byeol.xhtml#%s%s">%s</a>'%('b' if t=='D' else 'rb',slug(k),m.group(0))
    return re.sub(r'(별표\s?(\d+(?:의\d+)?))',f,seg)
def link_chapter(h):
    out=[];pos=0
    for m in re.finditer(r'<div class="sub (sd|sr)">(.*?)</div></div>',h,flags=re.S):
        out.append(h[pos:m.start()]); lv='D' if m.group(1)=='sd' else 'R'
        parts=re.split(r'(<a\b.*?</a>|<[^>]+>)',m.group(0),flags=re.S)
        out.append(''.join(p if p.startswith('<') else link_text(p,lv) for p in parts)); pos=m.end()
    out.append(h[pos:]); return ''.join(out)

zin=zipfile.ZipFile(EPUB); files={n:zin.read(n) for n in zin.namelist()}; zin.close()
for n in [n for n in files if n.startswith('OEBPS/img/')]: del files[n]
files.update(imgs); files['OEBPS/byeol.xhtml']=byeol_xhtml.encode('utf-8')
for n in [n for n in files if re.fullmatch(r'OEBPS/ch\d+\.xhtml',n)]:
    files[n]=link_chapter(files[n].decode('utf-8')).encode('utf-8')
# nav
nv=files['OEBPS/nav.xhtml'].decode('utf-8')
li=''.join('<li><a href="byeol.xhtml#%s">%s</a><ol>%s</ol></li>'%(sid,t,''.join('<li><a href="byeol.xhtml#%s">%s</a></li>'%(h,x) for h,x in items)) for sid,t,items in nav)
nv=re.sub(r'<li><a href="byeol\.xhtml[^"]*">[^<]*</a>(<ol>.*?</ol>)?</li></ol></nav>',lambda m:li+'</ol></nav>',nv,flags=re.S)
files['OEBPS/nav.xhtml']=nv.encode('utf-8')
# opf: 이미지 manifest 교체 + 수정일
op=files['OEBPS/content.opf'].decode('utf-8')
op=re.sub(r'<item id="m\d+"[^>]*/>','',op)
items=''.join('<item id="m%d" href="img/%s" media-type="image/jpeg"/>'%(i,n.split('/')[-1]) for i,n in enumerate(sorted(imgs)))
op=op.replace('</manifest>',items+'</manifest>')
op=re.sub(r'(<meta property="dcterms:modified">)[^<]*',r'\g<1>'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),op)
files['OEBPS/content.opf']=op.encode('utf-8')
# 쓰기: mimetype 첫 항목·무압축
order=['mimetype','META-INF/container.xml']+[n for n in files if n not in('mimetype','META-INF/container.xml')]
tmp=EPUB.with_suffix('.tmp')
with zipfile.ZipFile(tmp,'w') as z:
    for n in order:
        z.writestr(n,files[n],zipfile.ZIP_STORED if n=='mimetype' or n.endswith('.jpg') else zipfile.ZIP_DEFLATED)
tmp.replace(EPUB); print('OK',EPUB,round(EPUB.stat().st_size/1e6,1),'MB, images',len(imgs))
