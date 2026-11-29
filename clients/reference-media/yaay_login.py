"""Loopback-only email-code reconnection to Yaay; session storage is Keychain."""
import html
from http.server import HTTPServer, BaseHTTPRequestHandler
import secrets
import time
import queue
import threading
from urllib.parse import parse_qs
from yaay_api import authenticated, request, save_session, forget_session

SEND = '''mutation Reconnect($email:String!) { authentication { email {
  authenticate(email:$email, domainTarget:yaay) { challenge delivery resendInSeconds }
} } }'''
VERIFY = '''mutation Reconnect($email:String!, $code:String!) { authentication { email {
  magicCode(email:$email, code:$code) { __typename ... on MagicCodeValid { token } }
} } }'''


class Login(HTTPServer):
    def __init__(self, context):
        connected = authenticated(context)
        super().__init__(('127.0.0.1', 0), Handler)
        self.context, self.csrf, self.email = context, secrets.token_urlsafe(32), None
        self.timeout, self.resend_after = 0.1, 0
        self.connected = connected
        self.message = ''
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.jobs = queue.Queue(maxsize=1)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def pump(self):
        try:
            form, done = self.jobs.get_nowait()
        except queue.Empty:
            return
        try:
            self.process_form(form)
        except Exception:
            self.message = 'Connection could not be completed. Your previous saved session has not been replaced.'
        finally:
            done.set()

    def process_form(self, form):
        s = self
        action = form.get('action', [''])[0]
        if action == 'send' and time.time() >= s.resend_after:
            email = form.get('email', [''])[0].strip()
            if len(email) > 254 or '@' not in email:
                raise ValueError('invalid_email')
            result = request(s.context, SEND, {'email': email}, token='')['authentication']['email']['authenticate']
            s.resend_after = time.time() + max(60, result['resendInSeconds'])
            if result['delivery'] != 'sent':
                s.message = 'Yaay has temporarily limited sign-in codes. Try again after a few minutes.'
            else:
                s.email, s.message = email, 'Enter the code Yaay sent to your email.'
        elif action == 'verify' and s.email:
            code = form.get('code', [''])[0].strip()
            if not code or len(code) > 100:
                raise ValueError('invalid_code')
            result = request(s.context, VERIFY, {'email': s.email, 'code': code}, token='')['authentication']['email']['magicCode']
            if result['__typename'] != 'MagicCodeValid' or not authenticated(s.context, token=result['token']):
                s.message = 'That code did not establish a session. Check the code and try again.'
            else:
                save_session(result['token'])
                s.connected, s.email, s.message = True, None, 'Connected successfully.'
        elif action == 'forget' and s.connected:
            forget_session()
            s.connected, s.message = False, 'Saved session removed from this Mac. Archived media is retained.'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get('Host') != self.server.origin.removeprefix('http://') or self.path != '/':
            self.send_error(404)
            return
        s = self.server
        if s.connected:
            form = '<p>Yaay is connected. Close this collector browser to resume automatic retrieval.</p><button name="action" value="forget">Remove this Mac’s saved Yaay session</button>'
        elif s.email:
            form = '<label>Email code <input name="code" autocomplete="one-time-code" inputmode="numeric" required></label><button name="action" value="verify">Connect Yaay</button>'
        else:
            form = '<label>Your existing Yaay account email <input name="email" type="email" autocomplete="off" required></label><button name="action" value="send">Send my sign-in code</button>'
        page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Reconnect Yaay · Reference archive</title><style>
body{font:18px system-ui;max-width:560px;margin:10vh auto;padding:24px;color:#172526;background:#f3f5ef}
h1{font-size:32px}p{line-height:1.5}label{display:block;margin-top:24px}input,button{box-sizing:border-box;font:inherit;padding:12px;width:100%;margin-top:10px}button{background:#224c43;color:white;border:0;border-radius:5px;cursor:pointer}
</style><h1>Reconnect Yaay</h1><p>This local page connects your reference collector to Yaay. Your email and one-time code are sent only to yaaytravel.com. The validated session is saved in macOS Keychain, outside your vault.</p>'''
        page += '<p role="status">' + html.escape(s.message) + '</p><form method="post" action="/"><input type="hidden" name="csrf" value="' + s.csrf + '">' + form + '</form></html>'
        body = page.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        s = self.server
        if self.path != '/' or self.headers.get('Origin') != s.origin or self.headers.get('Host') != s.origin.removeprefix('http://'):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('invalid_form')
            form = parse_qs(self.rfile.read(size).decode())
            if not secrets.compare_digest(form.get('csrf', [''])[0], s.csrf):
                raise ValueError('invalid_form')
            done = threading.Event()
            s.jobs.put_nowait((form, done))
            if not done.wait(90):
                raise TimeoutError('login_timeout')
        except Exception:
            s.message = 'Connection could not be completed. Your previous saved session has not been replaced.'
        self.send_response(303)
        self.send_header('Location', '/')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
