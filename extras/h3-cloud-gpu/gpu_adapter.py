# -*- coding: utf-8 -*-
"""OpenTV 的显卡接口：OpenTV 以为自己连的是一台普通 ComfyUI，这里把请求换成我们在云显卡上跑通的 H3 流程。

OpenTV -> 这里（127.0.0.1:8188）-> 云显卡上的 ComfyUI（跑 H3）-> 这里 -> OpenTV
真正和显卡打交道的代码用 h3-bridge 里的 server.py，显卡地址和价格也在它的 config.json 里。
按 GNU AGPL-3.0 发布，见同目录 LICENSE。
每个任务存在 data\\任务号\\ 里：参考图、提示词、用了哪个模型文件、成片。OpenTV 关了也不会丢片子。
"""
import json, os, queue, sys, threading, time, urllib.parse, uuid
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get('H3_HOME', str(HERE / 'h3-bridge')))
import server as h3                                                   # noqa: E402

DATA = Path(os.environ.get('OPENTV_H3_DATA', HERE / 'data'))
UPLOADS = DATA / 'uploads'
PORT = int(os.environ.get('OPENTV_H3_PORT', 8188))
CKPT = 'minimax_h3_ref2va.safetensors'                                # 只报"参考图"版，首尾帧版我们没跑过
GIVE_UP = 600                                                         # 显卡断开超过 10 分钟就算失败

IMG = {'input': {'required': {'image': [[]]}}, 'output': ['IMAGE', 'MASK']}
CATALOG = {
    'LoadImage': IMG,
    'MiniMaxH3Loader': {'input': {'required': {'model_name': [[CKPT]]}}, 'output': ['MODEL']},
    'MiniMaxH3Sampler': {'input': {'required': {'model': ['MODEL'], 'prompt': ['STRING']}}, 'output': ['VIDEO']},
    'SaveVideo': {'input': {'required': {'video': ['VIDEO'], 'filename_prefix': ['STRING'], 'format': [['mp4']], 'codec': [['h264']]}}, 'output': []},
}


class Jobs:
    """h3.run_comfy 要的那几个方法：dir / update / get。"""

    def __init__(self):
        self.lock, self.items, self.wake = threading.RLock(), {}, queue.Queue()
        UPLOADS.mkdir(parents=True, exist_ok=True)

    def dir(self, tid):
        return DATA / tid

    def get(self, tid):
        with self.lock:
            return dict(self.items[tid]) if tid in self.items else None

    def update(self, tid, **kw):
        with self.lock:
            t = self.items[tid]
            if t['status'] == 'cancelled':
                raise h3.Fatal('已取消')
            if kw.get('note') and kw['note'] != t.get('note'):
                h3.log(f"{tid[:8]}  {kw['note']}")
            t.update(kw)
            h3.write_atomic(self.dir(tid) / 'task.json', json.dumps(t, ensure_ascii=False, indent=1))

    def add(self, t):
        with self.lock:
            self.items[t['id']] = t
        self.dir(t['id']).mkdir(parents=True, exist_ok=True)

    def cancel(self, tid):
        with self.lock:
            t = self.items.get(tid)
            if not t or t['status'] not in h3.ACTIVE:
                return
            self.update(tid, note='OpenTV 取消了')
            t['status'] = 'cancelled'
        if t.get('remote_id'):
            c = h3.Comfy(h3.config()['comfyui_url'])
            for path, body in (('/queue', {'delete': [t['remote_id']]}), ('/interrupt', {'prompt_id': t['remote_id']})):
                try:
                    c.call(path, json.dumps(body).encode(), {'Content-Type': 'application/json'}, 15, raw=True)
                except (h3.Fatal, h3.Offline) as e:
                    h3.log(f'取消时显卡没回应：{e}')


JOBS = Jobs()


def read_graph(g):
    """从 OpenTV 的流程里取出提示词、尺寸、时长和参考图。"""
    s = next((n['inputs'] for n in g.values() if n.get('class_type') == 'MiniMaxH3Sampler'), None)
    if not s or not str(s.get('prompt', '')).strip():
        raise ValueError('这个镜头没有提示词')
    names = []
    for n in g.values():
        if n.get('class_type') == 'LoadImage' and n['inputs']['image'] not in names:
            names.append(n['inputs']['image'])
    if not names:
        raise ValueError('这个镜头没接参考图。我们跑的 H3 要有参考图才能出片')
    for n in names:
        if Path(n).name != n or not (UPLOADS / n).is_file():
            raise ValueError(f'找不到参考图 {n}')
    w, h = h3.canvas(s['width'], s['height'])
    return {'prompt': str(s['prompt']), 'asked': f"{s['width']}x{s['height']} {s['frames']}帧", 'width': w, 'height': h,
            'frames': h3.frames_for(s['frames'] / (s.get('fps') or 24)), 'seed': int(s.get('seed') or 0) % 2 ** 32, 'uploads': names[:9]}


def work():
    while True:
        tid = JOBS.wake.get()
        out, lost = JOBS.dir(tid) / 'out.mp4', None
        while True:
            t = JOBS.get(tid)
            if t['status'] not in h3.ACTIVE:
                break
            try:
                if not t.get('models'):
                    JOBS.update(tid, models=h3.Comfy(h3.config()['comfyui_url']).models())    # 记下真正用的模型文件名
                JOBS.update(tid, status='running', started=t.get('started') or time.time())
                h3.run_comfy(JOBS, JOBS.get(tid), out)
                dur, sound = h3.check_clip(out)
                used = time.time() - JOBS.get(tid)['submitted']
                JOBS.update(tid, status='done', seconds=round(used), clip_seconds=dur, sound=sound,
                            yuan=round(used / 3600 * h3.config()['gpu_yuan_per_hour'], 3), note=f'出好了：{dur} 秒的片子，跑了 {used:.0f} 秒')
                break
            except h3.Offline as e:
                lost = lost or time.time()
                if time.time() - lost > GIVE_UP:
                    fail(tid, f'显卡断开超过 {GIVE_UP // 60} 分钟：{e}')
                    break
                if JOBS.get(tid)['status'] in h3.ACTIVE:
                    JOBS.update(tid, note=f'等显卡：{e}')
                time.sleep(3)
            except Exception as e:                                    # 一条坏了不能把后面的都拖住
                fail(tid, str(e))
                break


def fail(tid, why):
    if JOBS.get(tid)['status'] in h3.ACTIVE:
        JOBS.update(tid, status='error', error=why, note='失败：' + why)


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, body, code=200, kind='application/json; charset=utf-8'):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def local(self):                                                  # 只许本机程序用，挡住网页偷偷来调
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
        return host in ('127.0.0.1', 'localhost') and not self.headers.get('Origin')

    def do_GET(self):
        if not self.local():
            return self.out({'error': 'forbidden'}, 403)
        u = urllib.parse.urlparse(self.path)
        q, last = dict(urllib.parse.parse_qsl(u.query)), urllib.parse.unquote(u.path.split('/')[-1])
        if u.path == '/system_stats':
            try:
                return self.out(h3.Comfy(h3.config()['comfyui_url']).call('/system_stats', timeout=4))
            except (h3.Offline, h3.Fatal) as e:
                return self.out({'error': str(e)}, 503)
        if u.path == '/object_info':
            return self.out(CATALOG)
        if u.path.startswith('/object_info/'):
            return self.out({last: CATALOG[last]} if last in CATALOG else {})
        if u.path == '/queue':
            with JOBS.lock:
                by = lambda s: [[0, i] for i, t in JOBS.items.items() if t['status'] == s]
                return self.out({'queue_running': by('running'), 'queue_pending': by('queued')})
        if u.path.startswith('/history/'):
            t = JOBS.get(last)
            if not t or t['status'] in h3.ACTIVE:
                return self.out({})
            if t['status'] != 'done':
                return self.out({last: {'status': {'status_str': 'error', 'completed': False, 'messages': [
                    ['execution_error', {'exception_message': t.get('error', '已取消')}]]}, 'outputs': {}}})
            return self.out({last: {'status': {'status_str': 'success', 'completed': True}, 'outputs': {
                '9': {'videos': [{'filename': f'{last}.mp4', 'subfolder': '', 'type': 'output'}]}}}})
        if u.path == '/view':
            t = JOBS.get(Path(q.get('filename', '')).stem)
            if t and t['status'] == 'done':
                return self.out((JOBS.dir(t['id']) / 'out.mp4').read_bytes(), kind='video/mp4')
        self.out({'error': 'not found'}, 404)

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not self.local() or n > h3.MAX_BODY:
            self.close_connection = True
            return self.out({'error': 'forbidden'}, 403)
        if self.headers.get('Transfer-Encoding'):
            self.close_connection = True
            return self.out({'error': 'length required'}, 411)
        body = self.rfile.read(n)
        try:
            if self.path == '/upload/image':
                msg = BytesParser().parsebytes(b'Content-Type: ' + self.headers['Content-Type'].encode() + b'\r\n\r\n' + body)
                part = next(p for p in msg.get_payload() if p.get_param('name', header='content-disposition') == 'image')
                data = part.get_payload(decode=True)
                name = uuid.uuid4().hex + h3.image_ext(data)
                h3.write_atomic(UPLOADS / name, data)
                return self.out({'name': name, 'subfolder': '', 'type': 'input'})
            d = json.loads(body or b'{}')
            if self.path == '/prompt':
                t = {'id': str(uuid.uuid4()), 'status': 'queued', 'created': time.time(), **read_graph(d['prompt'])}
                JOBS.add(t)
                t['refs'] = []
                for k, name in enumerate(t['uploads']):
                    ref = f'ref_{k + 1}{Path(name).suffix}'
                    (JOBS.dir(t['id']) / ref).write_bytes((UPLOADS / name).read_bytes())
                    t['refs'].append(ref)
                JOBS.update(t['id'], note=f"收到一个镜头：{t['frames'] / 24:.1f} 秒，{len(t['refs'])} 张参考图")
                JOBS.wake.put(t['id'])
                return self.out({'prompt_id': t['id'], 'number': 0, 'node_errors': {}})
            if self.path == '/queue':
                for i in d.get('delete', []):
                    JOBS.cancel(i)
                return self.out({})
            if self.path == '/interrupt':
                if d.get('prompt_id'):
                    JOBS.cancel(d['prompt_id'])
                return self.out({})
        except (ValueError, KeyError, StopIteration, TypeError) as e:
            h3.log(f'没接受：{e}')
            return self.out({'error': {'type': 'invalid_prompt', 'message': str(e)}, 'node_errors': {}}, 400)
        self.out({'error': 'not found'}, 404)


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding='utf-8')
    ThreadingHTTPServer.allow_reuse_address = False                   # Windows 上不关掉它，两份能同时占一个端口
    s = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    threading.Thread(target=work, daemon=True).start()
    h3.log(f"显卡接口开好了：http://127.0.0.1:{PORT} -> {h3.config()['comfyui_url']}")
    s.serve_forever()


if __name__ == '__main__':
    main()
