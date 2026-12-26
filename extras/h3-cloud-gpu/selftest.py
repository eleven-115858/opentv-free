# -*- coding: utf-8 -*-
"""用假显卡把显卡接口测一遍，不花钱，不碰正在用的数据。用法：py -3.11 selftest.py"""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
H3 = Path(os.environ.get('H3_HOME', HERE / 'h3-bridge'))
FAKE = H3 / '测试' / 'fake_comfy.py'
sys.stdout.reconfigure(encoding='utf-8')
PNG = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:s=720x1280', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True).stdout


def req(url, data=None, head=None):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(url, data, head or {}), timeout=20) as r:
            b, c = r.read(), r.status
    except urllib.error.HTTPError as e:
        b, c = e.read(), e.code
    try:
        return c, json.loads(b)
    except ValueError:
        return c, b


class Case:
    def __init__(self, k, mode='', sec=1, fake=True):
        self.a, self.f = 18200 + k, 18300 + k
        self.tmp = Path(tempfile.mkdtemp())
        cfg = json.loads((H3 / 'config.json').read_text(encoding='utf-8')) if (H3 / 'config.json').exists() else {'gpu_yuan_per_hour': 3}
        (self.tmp / 'c.json').write_text(json.dumps({**cfg, 'comfyui_url': f'http://127.0.0.1:{self.f}'}), encoding='utf-8')
        self.ps = []
        self.args = [sys.executable, str(FAKE), str(self.f), str(sec), mode]
        if fake:
            self.start_fake()
        env = {**os.environ, 'H3_CONFIG': str(self.tmp / 'c.json'), 'OPENTV_H3_PORT': str(self.a), 'OPENTV_H3_DATA': str(self.tmp / 'd'), 'H3_DATA': str(self.tmp / 'h')}
        self.ps.append(subprocess.Popen([sys.executable, str(HERE / 'gpu_adapter.py')], env=env, stdout=open(self.tmp / 'log.txt', 'w', encoding='utf-8')))
        self.u = f'http://127.0.0.1:{self.a}'
        for _ in range(50):
            try:
                req(self.u + '/queue'); break
            except OSError:
                time.sleep(0.2)
        if fake:
            time.sleep(1)

    def start_fake(self):
        self.ps.append(subprocess.Popen(self.args))

    def upload(self):
        b = uuid.uuid4().hex
        body = (f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="a.png"\r\nContent-Type: image/png\r\n\r\n').encode() + PNG + f'\r\n--{b}--\r\n'.encode()
        return req(self.u + '/upload/image', body, {'Content-Type': f'multipart/form-data; boundary={b}'})[1]['name']

    def shot(self, n=1, frames=120, prompt='A woman walks in.', imgs=None):
        g = {str(i + 1): {'class_type': 'LoadImage', 'inputs': {'image': x}} for i, x in enumerate(imgs if imgs is not None else [self.upload() for _ in range(n)])}
        g['8'] = {'class_type': 'MiniMaxH3Loader', 'inputs': {'model_name': 'x'}}
        g['9'] = {'class_type': 'MiniMaxH3Sampler', 'inputs': {'model': ['8', 0], 'prompt': prompt, 'width': 720, 'height': 1280, 'frames': frames, 'fps': 24, 'seed': 7}}
        return req(self.u + '/prompt', json.dumps({'prompt': g}).encode(), {'Content-Type': 'application/json'})

    def end(self, i, sec=40):
        for _ in range(sec * 4):
            h = req(self.u + '/history/' + i)[1]
            if h:
                return h[i]
            time.sleep(0.25)
        return {'status': {'status_str': 'timeout'}}

    def graphs(self):
        return req(f'http://127.0.0.1:{self.f}/graphs')[1]

    def task(self, i):
        return json.loads((self.tmp / 'd' / i / 'task.json').read_text(encoding='utf-8'))

    def close(self):
        for p in self.ps:
            p.kill()


def normal():
    c = Case(1)
    ids = [c.shot(2)[1]['prompt_id'], c.shot(1, 24)[1]['prompt_id']]
    r = [c.end(i) for i in ids]
    f = r[0]['outputs']['9']['videos'][0]['filename']
    code, mp4 = req(c.u + '/view?filename=' + f + '&type=output')
    g, t = c.graphs(), c.task(ids[0])
    n = g[0]['8']['inputs']
    yield '出片能取回', code == 200 and mp4[4:8] == b'ftyp'
    yield '尺寸 544×960、帧数合 H3 规矩', (n['width'], n['height'], n['length'] % 17) == (544, 960, 5)
    yield '两张参考图都送到', 'ref_images.ref_image_1' in n
    yield '太短的镜头补到 4 秒', g[1]['8']['inputs']['length'] >= 96
    yield '记下了模型文件名和花费', 'ref2va_pruned_fp8' in t['models']['unet'] and t['yuan'] >= 0
    yield '没提示词会拒绝', c.shot(1, prompt=' ')[0] == 400
    yield '没参考图会拒绝', c.shot(imgs=[])[0] == 400
    yield '不许跳出文件夹取图', c.shot(imgs=['..\\..\\c.json'])[0] == 400
    yield '网页来调会被挡', req(c.u + '/queue', b'{}', {'Origin': 'http://evil.test'})[0] == 403
    yield '节点清单齐', set(req(c.u + '/object_info')[1]) == {'LoadImage', 'MiniMaxH3Loader', 'MiniMaxH3Sampler', 'SaveVideo'}
    yield '能报显卡型号', '5090' in req(c.u + '/system_stats')[1]['devices'][0]['name']
    c.close()


def broken(k, mode):
    c = Case(k, mode)
    a = c.end(c.shot()[1]['prompt_id'])
    yield f'显卡出错（{mode}）会报失败', a['status']['status_str'] == 'error'
    c.close()


def offline():
    c = Case(4, fake=False)
    yield '显卡没开时测试连接会说连不上', req(c.u + '/system_stats')[0] == 503
    i = c.shot()[1]['prompt_id']
    time.sleep(3)
    waiting = not req(c.u + '/history/' + i)[1]
    c.start_fake()
    yield '显卡晚开，任务等着，连上后接着跑', waiting and c.end(i)['status']['status_str'] == 'success'
    c.close()


def cancel():
    c = Case(5, sec=6)
    a, b = c.shot()[1]['prompt_id'], c.shot()[1]['prompt_id']
    time.sleep(3)
    req(c.u + '/queue', json.dumps({'delete': [a]}).encode())
    yield '取消一条，后一条照跑', c.end(a)['status']['status_str'] == 'error' and c.end(b)['status']['status_str'] == 'success'
    c.close()


with ThreadPoolExecutor() as ex:
    res = [x for f in [ex.submit(lambda g=g: list(g)) for g in (normal(), broken(2, 'error'), broken(3, 'broken'), offline(), cancel())] for x in f.result()]
for name, ok in res:
    print('✓' if ok else '✗ 没过', name)
print(f'{sum(o for _, o in res)}/{len(res)} 项通过')
sys.exit(not all(o for _, o in res))
