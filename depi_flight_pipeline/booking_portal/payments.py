"""Transactional sandbox payment state machine, injected with portal DB helpers.

There is deliberately no live-card adapter and no PAN, CVV or expiry-date field.
All amounts are integer minor units in EGP and are derived from the saved fare.
"""
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone

from psycopg2.extras import RealDictCursor, Json
from security import ApiError, verify_notification

SCHEMA = '''
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS owner_session uuid REFERENCES portal_sessions(session_id);
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS payment_method text NOT NULL DEFAULT 'Legacy';
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS payment_status text NOT NULL DEFAULT 'Legacy';
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS expires_at timestamptz;
CREATE INDEX IF NOT EXISTS bookings_owner ON bookings(owner_session, created_at DESC);
CREATE TABLE IF NOT EXISTS payment_attempts (
  payment_id uuid PRIMARY KEY, booking_id bigint NOT NULL REFERENCES bookings,
  method text NOT NULL CHECK(method IN ('Card','Cash')),
  state text NOT NULL CHECK(state IN ('Pending','Paid','Failed','Expired','Cancelled','RefundPending','Refunded')),
  amount_minor integer NOT NULL CHECK(amount_minor>0), currency text NOT NULL CHECK(currency='EGP'),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  expires_at timestamptz NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS payment_booking ON payment_attempts(booking_id,created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS payment_one_active ON payment_attempts(booking_id)
  WHERE state IN ('Pending','Paid');
CREATE TABLE IF NOT EXISTS payment_audit (
  audit_id bigserial PRIMARY KEY, payment_id uuid NOT NULL REFERENCES payment_attempts,
  event_key text UNIQUE NOT NULL, state text NOT NULL, actor text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS payment_notifications (
  event_id uuid PRIMARY KEY, payment_id uuid NOT NULL REFERENCES payment_attempts,
  payload_hash text NOT NULL, result text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cash_receipts (
  request_key uuid UNIQUE NOT NULL, receipt_reference text UNIQUE NOT NULL,
  booking_id bigint UNIQUE NOT NULL REFERENCES bookings,
  amount_minor integer NOT NULL CHECK(amount_minor>0), cashier_session uuid NOT NULL REFERENCES portal_sessions,
  created_at timestamptz NOT NULL DEFAULT now()
);
'''


def strict_body(body, keys):
    if not isinstance(body, dict) or set(body) != set(keys):
        raise ApiError(400, 'حقول الطلب غير صحيحة؛ لا ترسل بيانات بطاقة')


def uid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ApiError(400, 'معرّف الطلب غير صالح') from None


class PaymentService:
    def __init__(self, connect, enqueue, serialize, webhook_secret):
        self.connect, self.enqueue, self.serialize = connect, enqueue, serialize
        self.webhook_secret = webhook_secret

    @staticmethod
    def audit(cur, payment, key, actor):
        cur.execute('''INSERT INTO payment_audit(payment_id,event_key,state,actor)
            VALUES (%s,%s,%s,%s)''', (payment['payment_id'], key, payment['state'], actor))

    @staticmethod
    def new_attempt(cur, booking):
        cur.execute('''INSERT INTO payment_attempts(payment_id,booking_id,method,state,amount_minor,currency,expires_at)
            VALUES (%s,%s,%s,'Pending',%s,'EGP',%s) RETURNING *''',
            (str(uuid.uuid4()), booking['booking_id'], booking['payment_method'],
             int(booking['fare'] * 100), booking['expires_at']))
        payment = cur.fetchone()
        PaymentService.audit(cur, payment, 'created:' + str(payment['payment_id']), 'system')
        return payment

    @staticmethod
    def latest(cur, booking_id):
        cur.execute('SELECT * FROM payment_attempts WHERE booking_id=%s ORDER BY created_at DESC LIMIT 1', (booking_id,))
        return cur.fetchone()

    @staticmethod
    def owned(cur, booking_id, owner):
        cur.execute('SELECT * FROM bookings WHERE booking_id=%s AND owner_session=%s FOR UPDATE', (booking_id, owner))
        booking = cur.fetchone()
        if not booking:
            raise ApiError(404, 'الحجز غير موجود')
        return booking

    def state(self, cur, payment, state, key, actor):
        cur.execute('UPDATE payment_attempts SET state=%s,updated_at=now() WHERE payment_id=%s RETURNING *',
                    (state, payment['payment_id']))
        payment = cur.fetchone()
        self.audit(cur, payment, key, actor)
        return payment

    def booking_state(self, cur, booking, state, status=None):
        cur.execute('''UPDATE bookings SET payment_status=%s,status=%s,updated_at=now()
            WHERE booking_id=%s RETURNING *''', (state, status or booking['status'], booking['booking_id']))
        booking = cur.fetchone()
        self.enqueue(cur, booking)
        return booking

    def expire(self):
        # No reactivation after the hold deadline. Creation also excludes elapsed
        # holds from its capacity count, even before this periodic sweep runs.
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM bookings WHERE status='Pending' AND expires_at<=now() ORDER BY booking_id LIMIT 100 FOR UPDATE SKIP LOCKED")
            for booking in cur.fetchall():
                payment = self.latest(cur, booking['booking_id'])
                if payment and payment['state'] in ('Pending', 'Failed'):
                    self.state(cur, payment, 'Expired', 'expired:' + str(payment['payment_id']), 'system')
                self.booking_state(cur, booking, 'Expired', 'Cancelled')

    def checkout(self, booking_id, owner):
        self.expire()
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            booking = self.owned(cur, booking_id, owner)
            if booking['status'] != 'Pending' or booking['payment_method'] != 'Card':
                raise ApiError(409, 'الحجز غير متاح للدفع')
            payment = self.latest(cur, booking_id)
            if payment['state'] == 'Failed':
                payment = self.new_attempt(cur, booking)
                self.booking_state(cur, booking, 'Pending')
            if payment['state'] != 'Pending' or payment['expires_at'] <= datetime.now(timezone.utc):
                raise ApiError(409, 'انتهت مهلة الدفع؛ أنشئ حجزًا جديدًا')
            return self.public(payment)

    @staticmethod
    def public(payment):
        return dict(payment_id=str(payment['payment_id']), booking_id=str(payment['booking_id']),
                    method=payment['method'], state=payment['state'], amount_minor=payment['amount_minor'],
                    currency=payment['currency'], expires_at=payment['expires_at'].isoformat(), mode='sandbox',
                    checkout_url='/checkout/' + str(payment['payment_id']))

    def get_payment(self, payment_id, owner):
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('''SELECT p.* FROM payment_attempts p JOIN bookings b USING(booking_id)
                WHERE p.payment_id=%s AND b.owner_session=%s''', (uid(payment_id), owner))
            row = cur.fetchone()
            if not row:
                raise ApiError(404, 'عملية الدفع غير موجودة')
            return self.public(row)

    def notify(self, raw, timestamp, signature):
        verify_notification(raw, timestamp, signature, self.webhook_secret)
        try:
            event = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, 'صيغة إشعار الدفع غير صحيحة') from None
        strict_body(event, ('event_id', 'payment_id', 'amount_minor', 'currency', 'outcome'))
        event_id, payment_id = uid(event['event_id']), uid(event['payment_id'])
        if (type(event['amount_minor']) is not int or event['currency'] != 'EGP'
                or event['outcome'] not in ('Paid', 'Failed')):
            raise ApiError(400, 'قيم إشعار الدفع غير صحيحة')
        digest = hashlib.sha256(raw).hexdigest()
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Serialize repeated event IDs before locking a booking. The receipt
            # and all business changes commit together, so failures remain retryable.
            cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,1))', (event_id,))
            cur.execute('SELECT * FROM payment_notifications WHERE event_id=%s', (event_id,))
            receipt = cur.fetchone()
            if receipt:
                if receipt['payload_hash'] != digest:
                    raise ApiError(409, 'إشعار مكرر بمحتوى مختلف')
                return dict(result=receipt['result'], duplicate=True)
            cur.execute('SELECT booking_id FROM payment_attempts WHERE payment_id=%s', (payment_id,))
            found = cur.fetchone()
            if not found:
                raise ApiError(404, 'عملية الدفع غير موجودة')
            cur.execute('SELECT * FROM bookings WHERE booking_id=%s FOR UPDATE', (found['booking_id'],))
            booking = cur.fetchone()
            cur.execute('SELECT * FROM payment_attempts WHERE payment_id=%s FOR UPDATE', (payment_id,))
            payment = cur.fetchone()
            if (payment['method'] != 'Card' or payment['amount_minor'] != event['amount_minor']
                    or payment['currency'] != event['currency']):
                raise ApiError(409, 'المبلغ أو العملة لا يطابقان الحجز')
            latest = self.latest(cur, booking['booking_id'])
            active = (str(latest['payment_id']) == payment_id and payment['state'] == 'Pending'
                      and booking['status'] == 'Pending' and payment['expires_at'] > datetime.now(timezone.utc))
            result = 'ignored'
            if event['outcome'] == 'Paid' and payment['state'] not in ('Paid', 'RefundPending', 'Refunded'):
                result = 'Paid' if active else 'RefundPending'
                self.state(cur, payment, result, 'webhook:' + event_id, 'sandbox-provider')
                if active:
                    self.booking_state(cur, booking, 'Paid', 'Confirmed')
                elif booking['status'] != 'Confirmed':
                    # A late success must never resurrect a cancelled/expired hold.
                    current = self.latest(cur, booking['booking_id'])
                    if current['state'] == 'Pending':
                        self.state(cur, current, 'Cancelled', 'superseded:' + event_id, 'system')
                    self.booking_state(cur, booking, 'RefundPending', 'Cancelled')
            elif event['outcome'] == 'Failed' and active:
                result = 'Failed'
                self.state(cur, payment, result, 'webhook:' + event_id, 'sandbox-provider')
                self.booking_state(cur, booking, 'Failed')
            cur.execute('''INSERT INTO payment_notifications(event_id,payment_id,payload_hash,result)
                VALUES (%s,%s,%s,%s)''', (event_id, payment_id, digest, result))
            return dict(result=result, duplicate=False)

    def cancel_locked(self, cur, booking):
        if booking['status'] == 'Cancelled':
            return booking
        payment = self.latest(cur, booking['booking_id'])
        state = 'Cancelled'
        if payment:
            state = 'RefundPending' if payment['state'] == 'Paid' else 'Cancelled'
            self.state(cur, payment, state, 'cancelled:' + str(payment['payment_id']), 'customer')
        return self.booking_state(cur, booking, state, 'Cancelled')

    def collect_cash(self, booking_id, body, request_key, cashier):
        strict_body(body, ('receipt_reference', 'amount_minor'))
        key = uid(request_key)
        receipt = body['receipt_reference']
        if not isinstance(receipt, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,64}', receipt):
            raise ApiError(400, 'رقم الإيصال التجريبي غير صالح')
        self.expire()
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,2))', (key,))
            cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,3))', (receipt,))
            cur.execute('SELECT * FROM cash_receipts WHERE request_key=%s OR receipt_reference=%s', (key, receipt))
            old = cur.fetchone()
            if old:
                if (str(old['booking_id']) != str(booking_id) or old['receipt_reference'] != receipt
                        or old['amount_minor'] != body['amount_minor']):
                    raise ApiError(409, 'طلب التحصيل مكرر بمحتوى مختلف')
                return dict(collected=True, duplicate=True)
            cur.execute('SELECT * FROM bookings WHERE booking_id=%s FOR UPDATE', (booking_id,))
            booking = cur.fetchone()
            if not booking or booking['payment_method'] != 'Cash':
                raise ApiError(404, 'الحجز النقدي غير موجود')
            payment = self.latest(cur, booking_id)
            if payment['state'] != 'Pending' or booking['status'] != 'Pending':
                raise ApiError(409, 'الحجز غير متاح للتحصيل')
            if type(body['amount_minor']) is not int or body['amount_minor'] != payment['amount_minor']:
                raise ApiError(409, 'المبلغ أو العملة لا يطابقان الحجز')
            if payment['expires_at'] <= datetime.now(timezone.utc):
                raise ApiError(409, 'انتهت مهلة الدفع؛ أنشئ حجزًا جديدًا')
            cur.execute('''INSERT INTO cash_receipts(request_key,receipt_reference,booking_id,amount_minor,cashier_session)
                VALUES (%s,%s,%s,%s,%s)''', (key, receipt, booking_id, payment['amount_minor'], cashier))
            self.state(cur, payment, 'Paid', 'cash:' + key, 'cashier:' + str(cashier))
            self.booking_state(cur, booking, 'Paid', 'Confirmed')
            return dict(collected=True, duplicate=False)

    def refund(self, payment_id, cashier):
        with self.connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT booking_id FROM payment_attempts WHERE payment_id=%s', (uid(payment_id),))
            found = cur.fetchone()
            if not found:
                raise ApiError(404, 'عملية الدفع غير موجودة')
            cur.execute('SELECT * FROM bookings WHERE booking_id=%s FOR UPDATE', (found['booking_id'],))
            booking = cur.fetchone()
            cur.execute('SELECT * FROM payment_attempts WHERE payment_id=%s', (payment_id,))
            payment = cur.fetchone()
            if payment['state'] == 'Refunded':
                return dict(refunded=True, duplicate=True)
            if payment['state'] != 'RefundPending':
                raise ApiError(409, 'العملية غير متاحة للاسترداد')
            self.state(cur, payment, 'Refunded', 'refund:' + str(payment_id), 'cashier:' + str(cashier))
            cur.execute("SELECT 1 FROM payment_attempts WHERE booking_id=%s AND state='RefundPending'", (booking['booking_id'],))
            if not cur.fetchone() and booking['status'] == 'Cancelled':
                self.booking_state(cur, booking, 'Refunded')
            return dict(refunded=True, duplicate=False)
