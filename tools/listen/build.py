"""장별 듣기 MP3 만들기: data.json -> listen/audio/ch{장}.mp3(일반), ch{장}q.mp3(빈칸 퀴즈), ch{장}.json(시간표)
사용: python3 tools/listen/build.py [--count] [--voice 이름] [--cache 폴더] [장번호 ...]

- Google Cloud Text-to-Speech를 불러 문단별 음성을 받는다. 퀴즈판은 빈칸 앞에 SSML <break>와 <mark>를 넣고,
  그 자리에서 음성을 잘라 '삐 + 쉼'을 끼운 뒤 정답부터 이어 붙인다.
- 문단마다 받은 음성은 캐시 폴더에 두므로, 개정 뒤에는 바뀐 문단만 다시 만든다.
- 키는 환경 변수 GOOGLE_TTS_API_KEY에서 읽는다(없으면 헤더 없이 보냄: 프록시가 키를 붙이는 환경용).
필요: python3, numpy, ffmpeg(libmp3lame)"""
import argparse, base64, hashlib, html, json, os, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

import script

SR = 24000
GAP = 3.0          # 삐 소리 뒤 쉬는 시간(초)
BITRATE = '32k'
OUT = os.path.join(script.ROOT, 'listen', 'audio')
API = 'https://texttospeech.googleapis.com/v1beta1/text:synthesize'
A, B = '\ue000', '\ue001'


def ssml(item, quiz=False):
    """퀴즈판은 정답 첫소리가 앞말에 붙지 않게 빈칸 앞에 짧은 쉼을 둔다"""
    pause = '<break time="250ms"/>' if quiz else ''
    t = script.speak(''.join(A + s + B if q else s for s, q in item['seg']))
    t = html.escape(t, quote=False)
    n = 0
    while A in t:
        t = t.replace(A, f'{pause}<mark name="a{n}"/>', 1).replace(B, '', 1)
        n += 1
    return f'<speak>{t}</speak>', n


def synth(item, voice, cache, quiz=False):
    """(int16 배열, {표시: 초})"""
    s, n = ssml(item, quiz)
    base = os.path.join(cache, hashlib.sha256((voice + s).encode()).hexdigest()[:24])
    if not os.path.exists(base + '.json'):
        body = json.dumps({'input': {'ssml': s}, 'voice': {'languageCode': 'ko-KR', 'name': voice},
                           'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': SR},
                           'enableTimePointing': ['SSML_MARK']}).encode()
        head = {'Content-Type': 'application/json'}
        if os.environ.get('GOOGLE_TTS_API_KEY'):
            head['X-Goog-Api-Key'] = os.environ['GOOGLE_TTS_API_KEY']
        for k in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(API, body, head), timeout=60) as r:
                    res = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503) or k == 5:
                    sys.exit(f'{item["a"]}: HTTP {e.code} {e.read().decode()[:400]}')
            except OSError:
                if k == 5:
                    raise
            time.sleep(2 ** k)
        wav = base64.b64decode(res['audioContent'])
        pcm = wav[wav.index(b'data') + 8:]
        marks = {t['markName']: t.get('timeSeconds', 0) for t in res.get('timepoints', [])}
        missing = [f'a{i}' for i in range(n) if f'a{i}' not in marks]
        if missing:
            sys.exit(f'{item["a"]}: 표시 시각이 오지 않음 {missing}')
        open(base + '.pcm', 'wb').write(pcm)
        json.dump(marks, open(base + '.json', 'w'))
    pcm = np.frombuffer(open(base + '.pcm', 'rb').read(), dtype='<i2')
    return pcm, json.load(open(base + '.json'))


def silence(sec):
    return np.zeros(int(SR * sec), dtype='<i2')


def beep():
    t = np.arange(int(SR * .18)) / SR
    env = np.minimum(1, np.minimum(t, t[::-1]) / .01)
    return (np.sin(2 * np.pi * 880 * t) * env * 4500).astype('<i2')


def quiet_cut(pcm, sec):
    """표시 시각 바로 앞 쉼에서 가장 조용한 지점(표본 번호)"""
    c, h = int(sec * SR), 240
    lo, hi = max(0, c - int(.2 * SR)), min(len(pcm), c + int(.03 * SR))
    if hi - lo < 2 * h:
        return min(max(c, 0), len(pcm))
    e = np.convolve(np.abs(pcm[lo:hi].astype(np.float32)), np.ones(h), 'valid')
    return lo + int(e.argmin()) + h // 2


def faded(x, head, tail):
    x = x.astype(np.float32)
    n = min(int(SR * .006), len(x))
    r = np.linspace(0, 1, n)
    if head and n:
        x[:n] *= r
    if tail and n:
        x[-n:] *= r[::-1]
    return x.astype('<i2')


def quiz_audio(item, pcm, marks):
    """빈칸마다 삐 + 쉼을 끼운 음성, 정답이 나오는 시각들"""
    out, at, last, n, pos = [], [], 0, 0, 0

    def add(x):
        nonlocal pos
        out.append(x)
        pos += len(x)
    for _, q in item['seg']:
        if not q:
            continue
        cut = max(last, quiet_cut(pcm, marks[f'a{n}']))
        add(faded(pcm[last:cut], last > 0, True))
        for x in (silence(.12), beep(), silence(GAP)):
            add(x)
        at.append(pos / SR)
        last, n = cut, n + 1
    add(faded(pcm[last:], last > 0, False))
    return np.concatenate(out), at


def encode(pcm, path, title, album, track, heads):
    """MP3 + ID3 제목과 조문별 챕터 표시"""
    esc = lambda s: ''.join('\\' + c if c in '=;#\\\n' else c for c in s)
    meta = [';FFMETADATA1', 'title=' + esc(title), 'album=' + esc(album), 'artist=국민건강보험법 듣기', f'track={track}']
    end = int(len(pcm) / SR * 1000)
    for (s, t), nxt in zip(heads, heads[1:] + [(end / 1000, '')]):
        meta += ['[CHAPTER]', 'TIMEBASE=1/1000', f'START={int(s * 1000)}', f'END={int(nxt[0] * 1000)}', 'title=' + esc(t)]
    mf = path + '.meta'
    open(mf, 'w', encoding='utf-8').write('\n'.join(meta) + '\n')
    try:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', '-', '-i', mf,
                        '-map', '0:a', '-map_metadata', '1', '-map_chapters', '1', '-c:a', 'libmp3lame', '-b:a', BITRATE,
                        '-id3v2_version', '3', path], input=pcm.tobytes(), check=True)
    finally:
        os.remove(mf)


def build(ch, voice, cache):
    items = ch['items']
    with ThreadPoolExecutor(4) as ex:
        audio = list(ex.map(lambda i: synth(i, voice, cache), items))
        quiz = list(ex.map(lambda i, x: synth(i, voice, cache, True) if any(q for _, q in i['seg']) else x, items, audio))
    os.makedirs(OUT, exist_ok=True)
    table = [dict(a=i['a'], g=i['g'], h=i['h'], lv=i['lv'], s=[i['show']] if i['h'] else
                  [[s] if q else s for s, q in i['seg']]) for i in items]
    info = {}
    for mode, key in (('', 'n'), ('q', 'q')):
        out, pos, heads = [], 0, []
        for i, (item, (pcm, marks)) in enumerate(zip(items, quiz if mode else audio)):
            if item['h'] and i:
                gap = silence(1.0 if items[i - 1]['g'] != item['g'] else .7)
                out.append(gap)
                pos += len(gap)
            at = []
            table[i][key] = round(pos / SR, 2)
            if mode and not item['h']:
                pcm, at = quiz_audio(item, pcm, marks)
                if at:
                    table[i]['r'] = [round(pos / SR + x, 2) for x in at]  # 정답 시각
            if item['h']:
                heads.append((pos / SR, item['show']))
            tail = silence(.45 if item['h'] else .3)
            out += [pcm, tail]
            pos += len(pcm) + len(tail)
        name = f"ch{ch['n']}{mode}.mp3"
        encode(np.concatenate(out), os.path.join(OUT, name), ch['name'] + (' (빈칸 퀴즈)' if mode else ''),
               '국민건강보험법 듣기' + (' - 빈칸 퀴즈' if mode else ''), f"{ch['n']}/9", heads)
        info[key] = dict(f=name, d=round(pos / SR), b=os.path.getsize(os.path.join(OUT, name)))
    json.dump(table, open(os.path.join(OUT, f"ch{ch['n']}.json"), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('chapters', nargs='*', type=int)
    ap.add_argument('--voice', default='ko-KR-Neural2-A')
    ap.add_argument('--cache', default=os.path.expanduser('~/.cache/nhis-tts'))
    ap.add_argument('--count', action='store_true', help='글자 수만 세기')
    a = ap.parse_args()
    data = json.load(open(os.path.join(script.ROOT, 'data.json'), encoding='utf-8'))
    chs = [c for c in script.chapters(data) if not a.chapters or c['n'] in a.chapters]
    if a.count:
        ns = [sum(len(script.speak(''.join(s for s, _ in i['seg']))) for i in c['items']) for c in chs]
        for c, n in zip(chs, ns):
            print(f"{c['name']}: {n:,}자, 빈칸 {sum(q for i in c['items'] for _, q in i['seg']):,}개")
        print(f'합계 {sum(ns):,}자')
        return
    os.makedirs(a.cache, exist_ok=True)
    ip = os.path.join(OUT, 'index.json')
    idx = json.load(open(ip, encoding='utf-8')) if os.path.exists(ip) else {'ch': {}}
    idx.update(src=[data['src'][k] for k in 'LDR'], voice=a.voice, gap=GAP)
    with ProcessPoolExecutor() as ex:
        done = list(ex.map(build, chs, [a.voice] * len(chs), [a.cache] * len(chs)))
    for c, info in zip(chs, done):
        idx['ch'][str(c['n'])] = dict(name=c['name'], **info)
        print(c['name'], {k: v for k, v in idx['ch'][str(c['n'])].items() if k != 'name'}, flush=True)
        idx['ch'] = dict(sorted(idx['ch'].items(), key=lambda kv: int(kv[0])))
        json.dump(idx, open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
