"""Локальний HTTP-сервер. Запуск: python server.py --demo --open"""
import argparse
import json
import re
import sqlite3
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from storage import ROOT, Problem, init, inventory, change

FILES = {'/': ('index.html', 'text/html; charset=utf-8'),
         '/styles.css': ('styles.css', 'text/css'),
         '/manifest.webmanifest': ('manifest.webmanifest','application/manifest+json'),
         **{'/'+x: (x, 'text/javascript') for x in ('app.js','dates.js','sw.js')},
         **{'/'+x: (x, 'image/png') for x in ('192.png','512.png')}}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, value, mime='application/json; charset=utf-8'):
        if not isinstance(value, bytes):
            value = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(value)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(value)

    def dispatch(self):
        path = urlsplit(self.path).path
        host = self.headers.get('Host', '')
        port = self.server.server_port
        if host not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            raise Problem(403, 'Лише локальний доступ.')
        db = self.server.database
        if self.command == 'GET':
            if path == '/api/lots':
                return self.reply(200, inventory(db))
            if path in FILES:
                filename, mime = FILES[path]
                return self.reply(200, (ROOT/'static'/filename).read_bytes(), mime)
        match = re.fullmatch(r'/api/lots/([1-9][0-9]{0,17})', path)
        if ((path == '/api/lots' and self.command == 'POST') or
                (match and self.command == 'PATCH')):
            if self.headers.get('Origin', 'http://'+host) != 'http://'+host:
                raise Problem(403, 'Інше джерело запиту.')
            if self.headers.get_content_type() != 'application/json':
                raise Problem(415, 'Потрібен формат JSON.')
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 8192:
                raise Problem(413, 'Неприпустимий розмір даних.')
            data = json.loads(self.rfile.read(size).decode())
            ident = int(match[1]) if match else None
            return self.reply(200 if match else 201, change(db, ident, data))
        raise Problem(404, 'Ресурс відсутній.')

    def handle_api(self):
        try:
            self.dispatch()
        except Problem as error:
            self.reply(error.status, {'error':str(error)})
        except (ValueError, RecursionError):
            self.reply(400, {'error':'Помилка формату запиту.'})
        except sqlite3.Error:
            self.reply(503, {'error':'База недоступна. Оновіть дані.'})

    do_GET = do_POST = do_PATCH = handle_api


def make_server(db, port=8765, demo=False):
    httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    httpd.database = db
    init(db, demo)
    return httpd


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--port', type=int)
    args = parser.parse_args()
    db = ROOT / ('demo.db' if args.demo else 'home.db')
    with make_server(db, args.port or (8766 if args.demo else 8765), args.demo) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print(url, db.name, 'Ctrl+C')
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
