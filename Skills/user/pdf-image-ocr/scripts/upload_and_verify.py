#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""webmgr 强制覆盖上传 + 远端/线上校验（凭据仅内存解密，禁止回显明文）。

用法：
 python upload_and_verify.py --base-dir /path/to/site --remote-root Zlib/books/book \
     --files index.html,full.html,001/audio.mp3,images/cover.jpg \
     --verify-http https://host/Zlib/books/book \
     --mem-file /Users/xxx/.workbuddy/memory/MEMORY.md \
     --crypto /Users/xxx/.workbuddy/skills/shared-secret-crypto/scripts/crypto_secret.py

要点：
 - 不做「同 size 跳过」——同名同大小可能是旧内容，音频改稿后尤其危险。
 - 每项上传后拉 list 比对远端 size；可选整文件下载比 MD5（静态服务忽略 Range 头）。
"""
import argparse, hashlib, importlib.util, json, os, re, sys, time, traceback
from urllib.parse import quote
from urllib.request import Request, urlopen


def load_password(mem_file, crypto_path, anchor):
    text = open(mem_file, encoding='utf-8').read()
    m = re.search(re.escape(anchor) + r'[^\n]*?(U2FsdGVkX1[A-Za-z0-9+/=]+)', text)
    if not m:
        raise RuntimeError('未找到密码密文（锚点: ' + anchor + '）')
    spec = importlib.util.spec_from_file_location('cs', crypto_path)
    cs = importlib.util.module_from_spec(spec); spec.loader.exec_module(cs)
    key = os.environ.get('DRAGON_KEY')
    if not key:
        raise RuntimeError('DRAGON_KEY 未设置')
    return cs.decrypt_text(m.group(1), key)   # 明文仅内存，绝不打印/落盘


def api(base, path, data=None, token=None, raw=False, method=None):
    headers = {}
    if token: headers['Authorization'] = 'Bearer ' + token
    if data is not None and not raw:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(data).encode('utf-8')
    req = Request(base + path, data=data, headers=headers,
                  method=method or ('POST' if data is not None else 'GET'))
    with urlopen(req, timeout=90) as r:
        body = r.read()
    return body if raw else json.loads(body.decode('utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://weworkwos.tailf2b74d.ts.net')
    ap.add_argument('--base-dir', required=True)
    ap.add_argument('--remote-root', required=True)
    ap.add_argument('--files', required=True, help='相对路径，逗号分隔')
    ap.add_argument('--verify-http', default='', help='线上 URL 前缀；给定则整文件下载比 MD5')
    ap.add_argument('--mem-file', required=True)
    ap.add_argument('--crypto', required=True)
    ap.add_argument('--anchor', default='admin 密码密文')
    ap.add_argument('--log', default='/tmp/webmgr_upload_verify.log')
    a = ap.parse_args()

    def log(m):
        s = f'[{time.strftime("%H:%M:%S")}] {m}'
        print(s, flush=True)
        with open(a.log, 'a', encoding='utf-8') as f: f.write(s + '\n')

    try:
        pw = load_password(a.mem_file, a.crypto, a.anchor)
        res = api(a.base, '/webui/api/webmgr/login', {'username': 'admin', 'password': pw})
        if not res.get('ok'):
            raise RuntimeError('登录失败')
        token = res['token']; log('登录成功（token 不回显）')
    except Exception:
        log('认证失败\n' + traceback.format_exc()[:800]); return 2

    def remote_size(rd, name):
        try:
            d = api(a.base, '/webui/api/webmgr/list?path=' + quote(rd), token=token)
            for i in d.get('items', d.get('files', [])):
                if i['name'] == name: return i['size']
        except Exception: pass
        return None

    files = [x.strip() for x in a.files.split(',') if x.strip()]
    done = fail = bad = 0
    for n, rel in enumerate(files, 1):
        local = os.path.join(a.base_dir, rel)
        rd, name = a.remote_root + '/' + os.path.dirname(rel).replace('\\', '/'), os.path.basename(rel)
        rd = rd.rstrip('/')
        size = os.path.getsize(local)
        ok = False
        for attempt in range(3):
            try:
                data = open(local, 'rb').read()
                r = json.loads(api(a.base, '/webui/api/webmgr/upload?path=' + quote(rd) +
                                   '&name=' + quote(name), data=data, token=token,
                                   raw=True, method='POST'))
                if r.get('ok') and r.get('size') == size: ok = True; break
                log(f'  返回异常 {rd}/{name}: {str(r)[:120]}')
            except Exception as e:
                log(f'  第{attempt+1}次失败 {rd}/{name}: {type(e).__name__} {str(e)[:120]}')
            time.sleep(2 * (attempt + 1))
        if not ok:
            fail += 1; log(f'{n}/{len(files)} 失败 {rel}'); continue
        rs = remote_size(rd, name)
        if rs != size:
            bad += 1; log(f'{n}/{len(files)} 远端size不符 {rel} 本地{size} 远端{rs}'); continue
        web_ok = ''
        if a.verify_http:
            try:
                with urlopen(a.verify_http + '/' + rel, timeout=90) as r:
                    web = r.read(); ct = r.headers.get('Content-Type', '')
                local_md5 = hashlib.md5(open(local, 'rb').read()).hexdigest()
                web_ok = ' web=OK' if hashlib.md5(web).hexdigest() == local_md5 and len(web) == size else ' web=MD5不符'
                if 'MD5不符' in web_ok: bad += 1
            except Exception as e:
                web_ok = f' web=ERR({type(e).__name__})'; bad += 1
        done += 1
        log(f'{n}/{len(files)} 已覆盖 {rel} ({size/1024:.0f}KB){web_ok}')
    log(f'完成: 成功{done} 失败{fail} 异常{bad}')
    return 1 if (fail or bad) else 0


if __name__ == '__main__':
    try: sys.exit(main())
    except Exception:
        print('致命错误\n' + traceback.format_exc()[:1200], file=sys.stderr); sys.exit(2)
