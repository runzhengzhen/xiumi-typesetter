"""Loopback-only workbench, limited to one explicit workspace."""
import base64
import binascii
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import threading
from urllib.parse import unquote, urlsplit

from .core import (PACKAGE, ConflictError, article_digest, asset_path, document, export,
                   from_markdown, json_text, read_json, render, report, save_article,
                   revisions, revision_path, theme_for, theme_names, validate)


def make_server(workspace, port=8765):
    root = Path(workspace).resolve()
    validate(read_json(root / 'article.json'), root, allow_missing=True)
    token = secrets.token_urlsafe(32)
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # Article content and URLs are not recorded in access logs.

        def trusted_host(self):
            return self.headers.get('Host') in ('127.0.0.1:%d' % self.server.server_port,
                                                'localhost:%d' % self.server.server_port)

        def respond(self, status, body, kind='application/json; charset=utf-8'):
            if isinstance(body, (dict, list)):
                body = json_text(body)
            if isinstance(body, str):
                body = body.encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' https: data:; frame-src 'self' about:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.trusted_host():
                return self.respond(403, {'error': '只接受本机地址'})
            route = urlsplit(self.path).path
            try:
                if route == '/api/session':
                    self.respond(200, {'token': token, 'themes': {n: theme_for(n) for n in theme_names()}})
                elif route == '/api/article':
                    with lock:
                        self.respond(200, {'article': read_json(root / 'article.json'), 'digest': article_digest(root)})
                elif route == '/api/revisions':
                    with lock:
                        self.respond(200, revisions(root))
                elif route in ('/', '/app.js', '/style.css'):
                    path = PACKAGE / 'web' / ('index.html' if route == '/' else route[1:])
                    kind = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css'}[path.suffix]
                    self.respond(200, path.read_bytes(), kind + '; charset=utf-8')
                elif route.startswith('/assets/'):
                    source = unquote(route.lstrip('/'))
                    path = asset_path(root, source)
                    self.respond(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
                else:
                    self.respond(404, {'error': '页面不存在'})
            except (ValueError, OSError) as exc:
                self.respond(400, {'error': str(exc)})

        def do_POST(self):
            if not self.trusted_host() or self.headers.get('X-Xiumi-Token') != token:
                return self.respond(403, {'error': '本地会话校验失败，请重新打开工作台'})
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers['Host']:
                return self.respond(403, {'error': '拒绝跨站请求'})
            try:
                size = int(self.headers.get('Content-Length', '0'))
                route = urlsplit(self.path).path
                limit = 24 * 1024 * 1024 if route == '/api/upload' else 1024 * 1024
                if not 0 < size <= limit:
                    return self.respond(413, {'error': '请求超过大小限制'})
                payload = json.loads(self.rfile.read(size))
                if route == '/api/upload':
                    if not isinstance(payload, dict) or not isinstance(payload.get('data'), str):
                        raise ValueError('需要图片内容')
                    raw = base64.b64decode(payload['data'], validate=True)
                    ext = Path(str(payload.get('name', ''))).suffix.lower()
                    supported = ((ext == '.png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or
                                 (ext in ('.jpg', '.jpeg') and raw.startswith(b'\xff\xd8\xff')) or
                                 (ext == '.gif' and raw[:6] in (b'GIF87a', b'GIF89a')) or
                                 (ext == '.webp' and raw.startswith(b'RIFF') and raw[8:12] == b'WEBP'))
                    if not supported or not 0 < len(raw) <= 16 * 1024 * 1024:
                        raise ValueError('仅支持16MB以内的PNG、JPEG、GIF或WebP图片')
                    folder = root / 'assets'
                    if folder.is_symlink():
                        raise ValueError('素材目录不能是符号链接')
                    folder.mkdir(exist_ok=True)
                    target = folder / (hashlib.sha256(raw).hexdigest() + ext)
                    if target.is_symlink():
                        raise ValueError('素材文件不能是符号链接')
                    with lock:
                        if not target.exists():
                            with target.open('xb') as f:
                                f.write(raw)
                        elif target.read_bytes() != raw:
                            raise ValueError('已有文件内容不一致，未覆盖')
                    return self.respond(200, {'src': 'assets/' + target.name})
                if route == '/api/import-markdown':
                    if not isinstance(payload, dict) or not isinstance(payload.get('text'), str):
                        raise ValueError('需要Markdown文字')
                    article = from_markdown(payload['text'], theme=payload.get('theme', 'editorial'))
                    validate(article, root, allow_missing=True)
                    return self.respond(200, article)
                if route == '/api/revision':
                    if not isinstance(payload, dict):
                        raise ValueError('需要历史版本文件名')
                    with lock:
                        return self.respond(200, read_json(revision_path(root, payload.get('name'))))
                if route == '/api/save':
                    if not isinstance(payload, dict) or not isinstance(payload.get('expected_digest'), str):
                        raise ValueError('保存需要载入时的稿件版本，请重新载入工作台')
                    with lock:
                        digest = save_article(root, payload.get('article'), expected_digest=payload['expected_digest'])
                        return self.respond(200, {'saved_locally': True, 'saved_to_xiumi': False, 'digest': digest})
                article = validate(payload, root, allow_missing=True)
                with lock:
                    if route == '/api/render':
                        result = report(article, root, allow_missing=True)
                        fragment = render(article, root, '/', allow_missing=True)
                        return self.respond(200, {'html': document(fragment, article['title']),
                                                  'fragment': '' if result['missing_images'] else fragment, 'report': result})
                    if route == '/api/export':
                        return self.respond(200, export(root, article))
                self.respond(404, {'error': '接口不存在'})
            except ConflictError as exc:
                self.respond(409, {'error': str(exc)})
            except (ValueError, OSError, TypeError) as exc:
                self.respond(400, {'error': str(exc)})

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def serve(workspace, port=8765):
    server = make_server(workspace, port)
    print('秀米排版机：http://127.0.0.1:%d （Ctrl+C 停止）' % server.server_port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
