"""WSGI entry point for Render and the local coursework demonstration."""
import json
import mimetypes
import os
from pathlib import Path
from wsgiref.simple_server import make_server

from solver import SOLVERS, InputError

STATIC = Path(__file__).with_name('static')
ASSETS = {'/':'index.html','/styles.css':'styles.css','/app.js':'app.js','/examples.json':'examples.json'}


def response(start, status, content, mime):
    start(status, [('Content-Type', mime), ('Content-Length', str(len(content))),
                   ('X-Content-Type-Options', 'nosniff'),
                   ('Content-Security-Policy', "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")])
    return [content]


def json_response(start, status, value):
    return response(start,status,json.dumps(value,ensure_ascii=False).encode(), 'application/json; charset=utf-8')


def app(environ, start_response):
    path = environ['PATH_INFO']
    method = environ['REQUEST_METHOD']
    if path == '/health' and method == 'GET':
        return json_response(start_response,'200 OK',{'status':'ok'})
    if path in ASSETS and method == 'GET':
        file = STATIC / ASSETS[path]
        mime = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
        return response(start_response,'200 OK',file.read_bytes(),mime+'; charset=utf-8')
    if path.startswith('/api/calculate/') and method == 'POST':
        solve = SOLVERS.get(path.rsplit('/',1)[1])
        if solve is None:
            return json_response(start_response,'404 Not Found',{'error':'Задача не найдена.'})
        try:
            length = int(environ.get('CONTENT_LENGTH') or 0)
            if not 0 < length <= 32_000:
                raise ValueError
            values = json.loads(environ['wsgi.input'].read(length))
            if not isinstance(values, dict):
                raise ValueError
        except (ValueError, UnicodeError, RecursionError):
            return json_response(start_response,'400 Bad Request',{'error':'Не удалось прочитать данные формы.'})
        try:
            result = solve(values)
        except InputError as exc:
            return json_response(start_response,'422 Unprocessable Entity',{'error':str(exc)})
        return json_response(start_response,'200 OK',result)
    return json_response(start_response,'404 Not Found',{'error':'Страница не найдена.'})


if __name__ == '__main__':
    port = int(os.environ.get('PORT','8000'))
    with make_server('127.0.0.1',port,app) as server:
        print(f'Откройте http://127.0.0.1:{port}',flush=True)
        server.serve_forever()
