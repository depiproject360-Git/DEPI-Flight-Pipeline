"""Local-demo sessions, CSRF, request limits and signed sandbox notifications.

No card data or payment credentials belong in this application's requests.
The signature format is our sandbox protocol, not a real provider's protocol.
"""
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import threading
import time
from http.cookies import SimpleCookie, CookieError


class ApiError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def is_allowed_host(host, port, public_host=''):
    """Permit loopback development hosts and one explicitly configured public host."""
    return host in (f'localhost:{port}', f'127.0.0.1:{port}') or bool(public_host and host == public_host)


def load_secrets():
    """Read only two named settings, without executing or logging a local file."""
    path = Path(os.environ.get('PORTAL_SECRETS_FILE', Path(__file__).with_name('.env')))
    if path.is_file():
        for line in path.read_text(encoding='utf-8').splitlines():
            key, sep, value = line.partition('=')
            if sep and key in ('PORTAL_CASHIER_KEY', 'PAYMENT_WEBHOOK_SECRET'):
                os.environ.setdefault(key, value.strip())
    for key in ('PORTAL_CASHIER_KEY', 'PAYMENT_WEBHOOK_SECRET'):
        value = os.environ.get(key, '')
        if value and not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', value):
            raise RuntimeError(f'{key} must be a randomly generated URL-safe secret (43+ characters)')


load_secrets()
CASHIER_KEY = os.environ.get('PORTAL_CASHIER_KEY', '')
WEBHOOK_SECRET = os.environ.get('PAYMENT_WEBHOOK_SECRET', '')
COOKIE_SECURE = os.environ.get('PORTAL_COOKIE_SECURE', '0') == '1'
SESSION_SECONDS = 8 * 60 * 60
SESSION_SCHEMA = '''
CREATE TABLE IF NOT EXISTS portal_sessions (
  session_id uuid PRIMARY KEY,
  token_hash text UNIQUE NOT NULL,
  csrf_token text NOT NULL,
  expires_at timestamptz NOT NULL,
  cashier_until timestamptz
);
CREATE INDEX IF NOT EXISTS portal_sessions_expiry ON portal_sessions(expires_at);
'''


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def cookie_token(header):
    try:
        cookie = SimpleCookie()
        cookie.load(header or '')
        token = cookie['rahhal_session'].value
        return token if re.fullmatch(r'[A-Za-z0-9_-]{43}', token) else ''
    except (KeyError, ValueError, CookieError):
        return ''


def cookie_header(token):
    return (f'rahhal_session={token}; Path=/; HttpOnly; SameSite=Strict; '
            f'Max-Age={SESSION_SECONDS}' + ('; Secure' if COOKIE_SECURE else ''))


def sign_notification(raw, timestamp, secret):
    message = str(timestamp).encode() + b'.' + raw
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_notification(raw, timestamp, signature, secret, now=None):
    if not secret:
        raise ApiError(503, 'إشعارات الدفع غير مهيأة')
    if (not re.fullmatch(r'\d{10}', timestamp or '')
            or abs((time.time() if now is None else now) - int(timestamp)) > 300
            or not re.fullmatch(r'[0-9a-f]{64}', signature or '')
            or not hmac.compare_digest(sign_notification(raw, timestamp, secret), signature)):
        raise ApiError(401, 'توقيع إشعار الدفع غير صالح أو منتهي')


class RateLimiter:
    """Bounded per-process limits. A production gateway needs shared limits."""
    def __init__(self):
        self.lock = threading.Lock()
        self.buckets = {}

    def check(self, address, category='request', limit=120, window=60):
        now = time.monotonic()
        with self.lock:
            self.buckets = {k: v for k, v in self.buckets.items() if v[0] > now}
            key = (address, category)
            expires, count = self.buckets.get(key, (now + window, 0))
            if len(self.buckets) >= 10000 or count >= limit:
                raise ApiError(429, 'طلبات كثيرة؛ انتظر قليلًا ثم حاول')
            self.buckets[key] = (expires, count + 1)


LIMITER = RateLimiter()
