"""Local synthetic booking portal: PostgreSQL transactions + Kafka outbox."""
import csv
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import uuid
import time
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import psycopg2
from psycopg2.extras import RealDictCursor, Json
from kafka import KafkaProducer
from payments import PaymentService, SCHEMA as PAYMENT_SCHEMA, strict_body
from security import (ApiError, CASHIER_KEY, WEBHOOK_SECRET, COOKIE_SECURE, LIMITER,
                      SESSION_SCHEMA, SESSION_SECONDS, cookie_token, cookie_header, token_hash,
                      sign_notification, is_allowed_host)

ROOT = Path(__file__).resolve().parent
REFERENCE = Path(os.environ.get('FLIGHT_REFERENCE_DIR', '/opt/airflow/reference'))
PORT = int(os.environ.get('PORT', '8090'))
DB = dict(host=os.environ.get('PGHOST', 'postgres'), user=os.environ.get('PGUSER', 'airflow'),
          password=os.environ.get('PGPASSWORD', 'airflow'), dbname=os.environ.get('PORTAL_DB','flight_portal'), connect_timeout=5)
STOP = threading.Event()
WORKER = {'connected': False}


@contextmanager
def connect():
    connection = psycopg2.connect(**DB)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def rows(name):
    with (REFERENCE / (name + '.csv')).open(encoding='utf-8-sig', newline='') as stream:
        result = list(csv.DictReader(stream))
    extra = {'flight': 'international_flight', 'passenger': 'international_passenger'}.get(name)
    if extra and (REFERENCE / (extra + '.csv')).is_file():
        with (REFERENCE / (extra + '.csv')).open(encoding='utf-8-sig', newline='') as stream:
            result.extend(csv.DictReader(stream))
    return result


def departure_zone(flight):
    return reference('airport_reference', 'airport_code', flight['origin_airport_code']).get('timezone') or 'Africa/Cairo'


def price_for(flight_id, ticket_id):
    path = REFERENCE / 'international_fares.csv'
    if path.is_file():
        for fare in rows('international_fares'):
            if fare['flight_id'] == str(flight_id):
                return Decimal(fare['business_egp'] if int(ticket_id) == 9002 else fare['economy_egp'])
    return Decimal('3200.00') if int(ticket_id) == 9002 else Decimal('1500.00')


def catalog():
    result = {name: rows(name) for name in ('flight', 'passenger', 'ticket', 'payment', 'airport_reference')}
    for flight in result['flight']:
        flight['departure_timezone'] = departure_zone(flight)
        flight['economy_egp'] = str(price_for(flight['flight_id'], 9001))
        flight['business_egp'] = str(price_for(flight['flight_id'], 9002))
        flight['scheduled_departure_utc'] = datetime.fromisoformat(flight['scheduled_departure_time']).replace(
            tzinfo=ZoneInfo(flight['departure_timezone'])).astimezone(timezone.utc).isoformat()
    return result


def initialize():
    admin = psycopg2.connect(**dict(DB, dbname='postgres'))
    try:
        admin.autocommit = True
        with admin.cursor() as cur:
            cur.execute('SELECT 1 FROM pg_database WHERE datname=%s', (DB['dbname'],))
            if not cur.fetchone():
                from psycopg2 import sql
                cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(DB['dbname'])))
    finally:
        admin.close()
    with connect() as conn, conn.cursor() as cur:
        cur.execute('''CREATE SEQUENCE IF NOT EXISTS portal_booking_ids START 8000000000000000;
          CREATE TABLE IF NOT EXISTS inventory (flight_id integer PRIMARY KEY, capacity integer NOT NULL CHECK(capacity>0));
          CREATE TABLE IF NOT EXISTS bookings (
            booking_id bigint PRIMARY KEY DEFAULT nextval('portal_booking_ids'),
            request_key uuid UNIQUE NOT NULL, request_hash text NOT NULL,
            flight_id integer NOT NULL REFERENCES inventory, passenger_id integer NOT NULL,
            ticket_id integer NOT NULL, payment_id integer NOT NULL,
            status text NOT NULL CHECK(status IN ('Confirmed','Pending','Cancelled')),
            fare numeric(12,2) NOT NULL CHECK(fare>=0),
            created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now());
          CREATE TABLE IF NOT EXISTS outbox (
            id bigserial PRIMARY KEY, booking_id bigint NOT NULL REFERENCES bookings,
            event_id uuid UNIQUE NOT NULL, payload jsonb NOT NULL,
            delivered_at timestamptz, kafka_offset bigint, attempts integer NOT NULL DEFAULT 0);
          CREATE INDEX IF NOT EXISTS outbox_pending ON outbox(id) WHERE delivered_at IS NULL;''')
        cur.execute(SESSION_SCHEMA)
        cur.execute(PAYMENT_SCHEMA)
        for flight in rows('flight'):
            cur.execute('INSERT INTO inventory VALUES (%s,100) ON CONFLICT DO NOTHING', (int(flight['flight_id']),))


def reference(name, key, value):
    for row in rows(name):
        if row[key] == str(value):
            return row
    raise ValueError('الاختيار غير موجود في البيانات التجريبية')


def event_for(booking):
    f = reference('flight', 'flight_id', booking['flight_id'])
    p = reference('passenger', 'passenger_id', booking['passenger_id'])
    departure = datetime.fromisoformat(f['scheduled_departure_time']).replace(tzinfo=ZoneInfo(departure_zone(f)))
    return dict(event_id=uuid.uuid4().hex, run_id='booking_portal', booking_id=booking['booking_id'],
                passenger_id=booking['passenger_id'], first_name=p['first_name'], last_name=p['last_name'],
                gender=p['gender'], age=int(p['age']), flight_id=booking['flight_id'],
                flight_number=f['flight_number'], carrier_name=f['carrier_name'],
                origin_airport_code=f['origin_airport_code'], destination_airport_code=f['destination_airport_code'],
                scheduled_departure=departure.astimezone(timezone.utc).isoformat(),
                flight_status=booking['status'], ticket_id=booking['ticket_id'], payment_id=booking['payment_id'],
                fare_amount=str(booking['fare']), currency='EGP',
                booking_timestamp=booking['created_at'].isoformat(), contract_version=2,
                payment_state=booking.get('payment_status', 'Legacy'),
                payment_method=booking.get('payment_method', 'Legacy'), payment_mode='sandbox')


def enqueue(cur, booking):
    event = event_for(booking)
    cur.execute('INSERT INTO outbox(booking_id,event_id,payload) VALUES (%s,%s,%s)',
                (booking['booking_id'], event['event_id'], Json(event)))


def create_booking(body, request_key, owner):
    strict_body(body, ('flight_id', 'passenger_id', 'ticket_id', 'payment_id'))
    try:
        request_key = str(uuid.UUID(request_key))
        keys = ('flight_id', 'passenger_id', 'ticket_id', 'payment_id')
        if any(not re.fullmatch(r'\d{1,9}',str(body.get(key,''))) for key in keys):
            raise ValueError('Invalid reference IDs')
        fields = {key: int(body[key]) for key in keys}
    except (ValueError, TypeError, KeyError):
        raise ValueError('اختار الرحلة والراكب والدرجة وطريقة الدفع بشكل صحيح')
    for table, key in (('flight','flight_id'), ('passenger','passenger_id'), ('ticket','ticket_id'), ('payment','payment_id')):
        reference(table, key, fields[key])
    method = reference('payment', 'payment_id', fields['payment_id'])['payment_method']
    if method not in ('Card', 'Cash'):
        raise ApiError(400, 'اختار الدفع النقدي أو البطاقة التجريبية')
    fingerprint = hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Serialize retries of the same request, including requests for different flights.
        cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (request_key,))
        cur.execute('SELECT * FROM bookings WHERE request_key=%s', (request_key,))
        existing = cur.fetchone()
        if existing:
            if existing['request_hash'] != fingerprint or str(existing['owner_session']) != str(owner):
                raise ValueError('طلب مكرر بمحتوى مختلف؛ حدّث الصفحة وحاول مرة أخرى')
            return serialize(existing), False
        cur.execute('SELECT capacity FROM inventory WHERE flight_id=%s FOR UPDATE', (fields['flight_id'],))
        capacity = cur.fetchone()['capacity']
        cur.execute("""SELECT count(*) n FROM bookings WHERE flight_id=%s AND status<>'Cancelled'
            AND (status='Confirmed' OR expires_at IS NULL OR expires_at>now())""", (fields['flight_id'],))
        if cur.fetchone()['n'] >= capacity:
            raise ValueError('الرحلة مكتملة في النظام التجريبي؛ اختار رحلة أخرى')
        fare = price_for(fields['flight_id'], fields['ticket_id'])
        cur.execute('''INSERT INTO bookings(request_key,request_hash,flight_id,passenger_id,ticket_id,payment_id,
            status,fare,owner_session,payment_method,payment_status,expires_at)
          VALUES (%s,%s,%s,%s,%s,%s,'Pending',%s,%s,%s,'Pending',now()+interval '15 minutes') RETURNING *''',
                    (request_key, fingerprint, fields['flight_id'], fields['passenger_id'], fields['ticket_id'],
                     fields['payment_id'], fare, owner, method))
        booking = cur.fetchone()
        PaymentService.new_attempt(cur, booking)
        enqueue(cur, booking)
        return serialize(booking), True


def cancel_booking(booking_id, owner):
    with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        booking = PAYMENTS.owned(cur, booking_id, owner)
        return serialize(PAYMENTS.cancel_locked(cur, booking))


def serialize(booking):
    return {key: value.isoformat() if isinstance(value,datetime) else str(value) if isinstance(value,Decimal) or key == 'booking_id' else value
            for key, value in dict(booking).items() if key not in ('request_key', 'request_hash', 'owner_session')}


PAYMENTS = PaymentService(connect, enqueue, serialize, WEBHOOK_SECRET)


def session_for(token):
    if not token:
        return None
    with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute('''SELECT *,coalesce(cashier_until>now(),false) is_cashier
            FROM portal_sessions WHERE token_hash=%s AND expires_at>now()''', (token_hash(token),))
        return cur.fetchone()


def new_session():
    token = secrets.token_urlsafe(32)
    with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute('''INSERT INTO portal_sessions(session_id,token_hash,csrf_token,expires_at)
            VALUES (%s,%s,%s,now()+%s*interval '1 second') RETURNING *''',
            (str(uuid.uuid4()), token_hash(token), secrets.token_urlsafe(32), SESSION_SECONDS))
        return dict(cur.fetchone(), is_cashier=False), token


def dispatch_once(producer):
    # Ordered transactional outbox. A crash after ACK can replay an identical event ID;
    # analytics chooses the latest event per booking, not a global exactly-once claim.
    with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute('SELECT pg_try_advisory_xact_lock(8090001) AS locked')
        if not cur.fetchone()['locked']:
            return False
        cur.execute('SELECT * FROM outbox WHERE delivered_at IS NULL ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED')
        item = cur.fetchone()
        if not item:
            return False
        result = producer.send('flight_bookings', key=str(item['event_id']), value=item['payload']).get(timeout=20)
        cur.execute('UPDATE outbox SET delivered_at=now(),kafka_offset=%s,attempts=attempts+1 WHERE id=%s', (result.offset, item['id']))
        return True


def worker():
    producer = None
    next_expiry = 0
    while not STOP.is_set():
        try:
            if time.monotonic() >= next_expiry:
                PAYMENTS.expire()
                next_expiry = time.monotonic() + 5
            if producer is None:
                producer = KafkaProducer(bootstrap_servers=os.environ.get('KAFKA_BROKER','kafka:9092'),
                    acks='all', retries=3, enable_idempotence=True,
                    key_serializer=lambda value: value.encode(),
                    value_serializer=lambda value: json.dumps(value).encode())
            WORKER['connected'] = True
            if not dispatch_once(producer):
                STOP.wait(1)
        except Exception:
            WORKER['connected'] = False
            logging.exception('Outbox delivery failed; booking remains durable and queued')
            if producer:
                try:
                    producer.close(timeout=1)
                except Exception:
                    logging.exception('Failed to close unavailable Kafka producer')
            producer = None
            STOP.wait(5)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def reply(self, code, data, content_type='application/json; charset=utf-8', cookie=None):
        body = json.dumps(data, ensure_ascii=False, default=str).encode() if isinstance(data,(dict,list)) else data
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        if COOKIE_SECURE:
            self.send_header('Strict-Transport-Security', 'max-age=31536000')
        if cookie:
            self.send_header('Set-Cookie', cookie_header(cookie))
        self.end_headers()
        self.wfile.write(body)

    def guard(self):
        LIMITER.check(self.client_address[0])
        host = self.headers.get('Host', '')
        if not is_allowed_host(host, self.server.server_port, os.environ.get('PORTAL_PUBLIC_HOST', '')):
            raise ApiError(403, 'عنوان الخدمة غير مسموح')

    def require_session(self, cashier=False):
        session = session_for(cookie_token(self.headers.get('Cookie')))
        if not session:
            raise ApiError(401, 'انتهت الجلسة؛ حدّث الصفحة')
        if cashier and not session['is_cashier']:
            raise ApiError(403, 'هذه العملية تحتاج صلاحية كاشير')
        return session

    def read_body(self):
        if self.headers.get('Transfer-Encoding'):
            raise ApiError(400, 'صيغة الطلب غير صحيحة')
        size = int(self.headers.get('Content-Length', '0'))
        if size <= 0 or size > 4096:
            raise ApiError(413, 'حجم الطلب غير صالح')
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ApiError(400, 'صيغة الطلب غير صحيحة')
        return raw

    def do_GET(self):
        try:
            self.guard()
            path = urlsplit(self.path).path
            if path == '/api/session':
                token = cookie_token(self.headers.get('Cookie'))
                session = session_for(token)
                if not session:
                    LIMITER.check(self.client_address[0], 'new-session', 20)
                    session, token = new_session()
                return self.reply(200, dict(csrf_token=session['csrf_token'], is_cashier=session['is_cashier'],
                    cashier_enabled=bool(CASHIER_KEY), payment_mode='sandbox',
                    online_payments_enabled=bool(WEBHOOK_SECRET)), cookie=token)
            if path == '/api/catalog':
                result = catalog()
                result['payment'] = [p for p in result['payment'] if p['payment_method'] in ('Card','Cash')]
                return self.reply(200,result)
            match = re.fullmatch(r'/api/payments/([0-9a-f-]{36})', path)
            if match:
                session = self.require_session()
                return self.reply(200, PAYMENTS.get_payment(match[1], session['session_id']))
            if path == '/api/cashier/bookings':
                self.require_session(cashier=True)
                PAYMENTS.expire()
                with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute('''SELECT p.payment_id,b.booking_id,b.fare,b.status,b.payment_method,
                        p.state payment_status,p.amount_minor,p.expires_at FROM bookings b
                        JOIN payment_attempts p USING(booking_id)
                        WHERE (b.payment_method='Cash' AND b.status='Pending' AND p.state='Pending')
                          OR p.state='RefundPending' ORDER BY b.created_at DESC LIMIT 200''')
                    return self.reply(200, dict(bookings=[serialize(r) for r in cur.fetchall()]))
            if path in ('/api/health','/api/bookings','/api/summary'):
                session = self.require_session() if path != '/api/health' else None
                if session:
                    PAYMENTS.expire()
                with connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
                    if path == '/api/health':
                        cur.execute('SELECT 1')
                        return self.reply(200,dict(database='ready',kafka_connected=WORKER['connected']))
                    if path == '/api/bookings':
                        cur.execute('''SELECT b.*, NOT EXISTS(SELECT 1 FROM outbox o WHERE o.booking_id=b.booking_id
                          AND o.delivered_at IS NULL) AS published FROM bookings b WHERE owner_session=%s
                          ORDER BY created_at DESC LIMIT 200''', (session['session_id'],))
                        return self.reply(200,dict(bookings=[serialize(row) for row in cur.fetchall()]))
                    cur.execute("""SELECT count(*) total,count(*) FILTER(WHERE status='Confirmed') confirmed,
                        count(*) FILTER(WHERE status='Pending') pending,count(*) FILTER(WHERE status='Cancelled') cancelled
                        FROM bookings WHERE owner_session=%s""", (session['session_id'],))
                    summary = dict(cur.fetchone())
                    cur.execute('''SELECT count(*) n FROM outbox o JOIN bookings b USING(booking_id)
                        WHERE delivered_at IS NULL AND b.owner_session=%s''', (session['session_id'],))
                    summary['queued_events'] = cur.fetchone()['n']
                    summary['kafka_connected'] = WORKER['connected']
                    summary['analytics'] = None
                    try:
                        with closing(psycopg2.connect(**dict(DB,dbname='flight_analytics'))) as analytics, analytics.cursor(cursor_factory=RealDictCursor) as ac:
                            ac.execute('SELECT snapshot_id,loaded_at FROM analytics.refresh_audit ORDER BY loaded_at DESC LIMIT 1')
                            snapshot = ac.fetchone()
                            summary['analytics'] = dict(snapshot,loaded_at=snapshot['loaded_at'].isoformat()) if snapshot else None
                    except psycopg2.Error:
                        summary['analytics_unavailable'] = True
                    return self.reply(200,summary)
            files = {'/':'index.html','/app.js':'app.js','/i18n.js':'i18n.js','/style.css':'style.css'}
            if re.fullmatch(r'/checkout/[0-9a-f-]{36}', path):
                self.require_session()
                return self.reply(200,(ROOT/'static'/'checkout.html').read_bytes(),'text/html; charset=utf-8')
            files.update({'/checkout.js':'checkout.js'})
            if path not in files:
                return self.reply(404,dict(error='الصفحة غير موجودة'))
            mime = {'/':'text/html; charset=utf-8','/app.js':'text/javascript; charset=utf-8','/checkout.js':'text/javascript; charset=utf-8','/i18n.js':'text/javascript; charset=utf-8','/style.css':'text/css; charset=utf-8'}
            return self.reply(200,(ROOT/'static'/files[path]).read_bytes(),mime[path])
        except ApiError as error:
            self.reply(error.status, dict(error=str(error)))
        except Exception:
            logging.exception('GET failed')
            self.reply(503,dict(error='الخدمة غير متاحة مؤقتًا؛ حاول مرة أخرى'))

    def do_POST(self):
        try:
            self.guard()
            path = urlsplit(self.path).path
            raw = self.read_body()
            if path == '/api/payments/webhook':
                return self.reply(200, PAYMENTS.notify(raw, self.headers.get('X-Payment-Timestamp', ''),
                                                      self.headers.get('X-Payment-Signature', '')))
            origin = self.headers.get('Origin')
            scheme = 'https' if COOKIE_SECURE else 'http'
            if (self.headers.get('X-Portal-Request') != '1'
                or self.headers.get('Content-Type','').split(';')[0] != 'application/json'
                or (origin and origin != scheme + '://' + self.headers.get('Host'))):
                return self.reply(403,dict(error='الطلب غير مسموح'))
            session = self.require_session()
            if not hmac.compare_digest(self.headers.get('X-CSRF-Token', ''), session['csrf_token']):
                raise ApiError(403, 'رمز حماية الجلسة غير صالح؛ حدّث الصفحة')
            body = json.loads(raw)
            if not isinstance(body,dict):
                raise ValueError('صيغة الطلب غير صحيحة')
            if path == '/api/cashier/login':
                LIMITER.check(self.client_address[0], 'cashier-login', 5, 300)
                strict_body(body, ('key',))
                if not CASHIER_KEY or not isinstance(body['key'], str) or not hmac.compare_digest(body['key'], CASHIER_KEY):
                    raise ApiError(403, 'بيانات الكاشير غير صحيحة أو غير مهيأة')
                # Rotate the browser credential and CSRF token at privilege elevation.
                token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
                with connect() as conn, conn.cursor() as cur:
                    cur.execute('''UPDATE portal_sessions SET token_hash=%s,csrf_token=%s,
                        cashier_until=now()+interval '1 hour' WHERE session_id=%s''',
                        (token_hash(token), csrf, session['session_id']))
                return self.reply(200, dict(is_cashier=True, csrf_token=csrf), cookie=token)
            if path == '/api/cashier/logout':
                strict_body(body, ())
                token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
                with connect() as conn, conn.cursor() as cur:
                    cur.execute('UPDATE portal_sessions SET cashier_until=NULL,token_hash=%s,csrf_token=%s WHERE session_id=%s',
                                (token_hash(token), csrf, session['session_id']))
                return self.reply(200, dict(is_cashier=False, csrf_token=csrf), cookie=token)
            if path == '/api/bookings':
                if body.get('payment_id') in (1, '1') and not WEBHOOK_SECRET:
                    raise ApiError(503, 'الدفع التجريبي غير مهيأ؛ شغّل إعداد Sandbox')
                booking, created = create_booking(body,self.headers.get('Idempotency-Key',''),session['session_id'])
                return self.reply(201 if created else 200,dict(booking=booking))
            match = re.fullmatch(r'/api/bookings/(\d{1,18})/cancel',path)
            if match:
                strict_body(body, ())
                booking = cancel_booking(int(match[1]), session['session_id'])
                return self.reply(200 if booking else 404,dict(booking=booking) if booking else dict(error='الحجز غير موجود'))
            match = re.fullmatch(r'/api/bookings/(\d{1,18})/checkout',path)
            if match:
                strict_body(body, ())
                if not WEBHOOK_SECRET:
                    raise ApiError(503, 'الدفع التجريبي غير مهيأ؛ شغّل إعداد Sandbox')
                return self.reply(200, PAYMENTS.checkout(int(match[1]), session['session_id']))
            match = re.fullmatch(r'/api/payments/([0-9a-f-]{36})/simulate',path)
            if match:
                strict_body(body, ('outcome',))
                if body['outcome'] not in ('Paid','Failed'):
                    raise ApiError(400, 'اختار نتيجة تجريبية صحيحة')
                payment = PAYMENTS.get_payment(match[1], session['session_id'])
                event = dict(event_id=str(uuid.uuid4()),payment_id=payment['payment_id'],
                    amount_minor=payment['amount_minor'],currency=payment['currency'],outcome=body['outcome'])
                raw_event = json.dumps(event,sort_keys=True).encode()
                timestamp = str(int(time.time()))
                result = PAYMENTS.notify(raw_event, timestamp, sign_notification(raw_event,timestamp,WEBHOOK_SECRET))
                return self.reply(200, result)
            match = re.fullmatch(r'/api/cashier/bookings/(\d{1,18})/collect',path)
            if match:
                self.require_session(cashier=True)
                return self.reply(200, PAYMENTS.collect_cash(int(match[1]),body,self.headers.get('Idempotency-Key',''),session['session_id']))
            match = re.fullmatch(r'/api/cashier/payments/([0-9a-f-]{36})/refund',path)
            if match:
                self.require_session(cashier=True)
                strict_body(body, ())
                return self.reply(200, PAYMENTS.refund(match[1],session['session_id']))
            self.reply(404,dict(error='الطلب غير موجود'))
        except ApiError as error:
            self.reply(error.status, dict(error=str(error)))
        except (ValueError,TypeError):
            self.reply(400,dict(error='راجع اختيارات الحجز؛ القيم غير صحيحة أو الرحلة مكتملة'))
        except Exception:
            logging.exception('Booking transaction failed')
            self.reply(503,dict(error='لم نتأكد من حفظ الطلب. أعد المحاولة بنفس الطلب لتجنب التكرار'))


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    initialize()
    threading.Thread(target=worker,daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0',PORT),Handler).serve_forever()
