"""Private test entry point for Soundtrack's Flask app."""
import hmac
import os
import threading
import time
from collections import deque
from flask import Response, request
from app import app

USER = os.environ.get('PLAYER_USER', 'music')
PASSWORD = os.environ.get('PLAYER_PASSWORD', '')
if len(PASSWORD) < 16:
    raise RuntimeError('Set PLAYER_PASSWORD to a strong password of at least 16 characters.')

searches = deque()
lock = threading.Lock()

def matches(value, expected):
    return hmac.compare_digest((value or '').encode('utf-8'), expected.encode('utf-8'))

@app.before_request
def private_access():
    if request.path == '/healthz' and request.method in ('GET', 'HEAD'):
        return Response('ok', mimetype='text/plain')
    auth = request.authorization
    if not (auth and auth.type.lower() == 'basic' and
            matches(auth.username, USER) and matches(auth.password, PASSWORD)):
        return Response('Authentication required', 401, headers={
            'WWW-Authenticate': 'Basic realm="Private Music Player", charset="UTF-8"',
            'Cache-Control': 'no-store',
        })
    if request.path == '/api/search':
        now = time.monotonic()
        with lock:
            while searches and now - searches[0] >= 60:
                searches.popleft()
            if len(searches) >= 6:
                return Response('Search rate limit reached', 429, headers={'Retry-After': '60'})
            searches.append(now)
    # First-stage test: no server-side file downloads or storage.
    if request.path.startswith(('/api/download', '/api/file/')):
        return Response('Server-side downloads disabled during testing', 403)

@app.after_request
def private_cache(response):
    response.headers['Cache-Control'] = 'private, no-store'
    return response
