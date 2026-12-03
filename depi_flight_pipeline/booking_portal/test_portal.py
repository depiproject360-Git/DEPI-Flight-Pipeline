"""Isolated PostgreSQL integration checks. Never truncates operational bookings."""
import os
import json
import threading
import time
import unittest
import uuid
from unittest.mock import patch, Mock
from urllib.request import Request, urlopen
from urllib.error import HTTPError

os.environ['PORTAL_DB'] = 'portal_test_' + uuid.uuid4().hex
os.environ['PAYMENT_WEBHOOK_SECRET'] = 'w' * 43
os.environ['PORTAL_CASHIER_KEY'] = 'c' * 43
import server
from psycopg2 import sql
from security import ApiError, sign_notification, RateLimiter


class PortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.initialize()

    @classmethod
    def tearDownClass(cls):
        admin = server.psycopg2.connect(**dict(server.DB, dbname='postgres'))
        admin.autocommit = True
        try:
            with admin.cursor() as cur:
                cur.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(server.DB['dbname'])))
        finally:
            admin.close()

    def setUp(self):
        with server.connect() as conn, conn.cursor() as cur:
            cur.execute('TRUNCATE bookings,portal_sessions CASCADE; UPDATE inventory SET capacity=100')
        server.LIMITER.buckets.clear()
        self.owner = server.new_session()[0]['session_id']
        self.other = server.new_session()[0]['session_id']
        self.body = dict(flight_id=1001, passenger_id=5001, ticket_id=9001, payment_id=1)

    def book(self, **changes):
        return server.create_booking(dict(self.body, **changes), str(uuid.uuid4()), self.owner)[0]

    def payment(self, booking):
        return server.PAYMENTS.checkout(booking['booking_id'], self.owner)

    def event(self, payment, **changes):
        return dict(dict(event_id=str(uuid.uuid4()), payment_id=payment['payment_id'],
                         amount_minor=payment['amount_minor'], currency='EGP', outcome='Paid'), **changes)

    def notify(self, event, timestamp=None, signature=None):
        raw = json.dumps(event, sort_keys=True).encode()
        timestamp = timestamp or str(int(time.time()))
        return server.PAYMENTS.notify(raw, timestamp, signature or sign_notification(raw, timestamp, server.WEBHOOK_SECRET))

    def query(self, query, values=()):
        with server.connect() as conn, conn.cursor() as cur:
            cur.execute(query, values)
            return cur.fetchall() if cur.description else None

    def test_idempotency_price_and_rejected_card_fields(self):
        key = str(uuid.uuid4())
        first, created = server.create_booking(self.body, key, self.owner)
        second, again = server.create_booking(self.body, key, self.owner)
        self.assertTrue(created); self.assertFalse(again)
        self.assertEqual(first['booking_id'], second['booking_id'])
        self.assertEqual(first['fare'], '1500.00')
        self.assertEqual(first['status'], 'Pending')
        for change in ({'fare': 1}, {'card_number': 'synthetic'}, {'payment_id': 3}, {'passenger_id': True}):
            with self.assertRaises(ValueError): self.book(**change)
        with self.assertRaises(ValueError): server.create_booking(self.body, key, self.other)

    def test_rollback_booking_and_outbox(self):
        with patch.object(server, 'enqueue', side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError): self.book()
        for table in ('bookings', 'payment_attempts', 'payment_audit', 'outbox'):
            self.assertEqual(self.query('SELECT count(*) FROM ' + table)[0][0], 0)

    def test_signed_payment_replay_and_atomic_outbox(self):
        payment = self.payment(self.book())
        event = self.event(payment)
        with patch.object(server.PAYMENTS, 'enqueue', side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError): self.notify(event)
        self.assertEqual(self.query('SELECT count(*) FROM payment_notifications')[0][0], 0)
        self.assertEqual(server.PAYMENTS.get_payment(payment['payment_id'], self.owner)['state'], 'Pending')
        self.assertEqual(self.notify(event)['result'], 'Paid')
        self.assertTrue(self.notify(event)['duplicate'])
        self.assertEqual(self.query('SELECT status,payment_status FROM bookings')[0], ('Confirmed', 'Paid'))
        self.assertEqual(self.query('SELECT count(*) FROM outbox')[0][0], 2)
        with self.assertRaises(ApiError): self.notify(dict(event, outcome='Failed'))

    def test_forged_stale_wrong_amount_currency_and_owner(self):
        payment = self.payment(self.book())
        for kwargs in ({'signature': '0'*64}, {'timestamp': str(int(time.time())-301)}):
            with self.assertRaises(ApiError) as error: self.notify(self.event(payment), **kwargs)
            self.assertEqual(error.exception.status, 401)
        for changes in ({'amount_minor': 1}, {'amount_minor': True}, {'currency': 'USD'}, {'cvv': 'synthetic'}):
            with self.assertRaises(ApiError): self.notify(self.event(payment, **changes))
        with self.assertRaises(ApiError) as error: server.PAYMENTS.get_payment(payment['payment_id'], self.other)
        self.assertEqual(error.exception.status, 404)
        with self.assertRaises(ApiError): server.cancel_booking(payment['booking_id'], self.other)
        self.assertEqual(self.query('SELECT status FROM bookings')[0][0], 'Pending')

    def test_failed_retry_late_success_and_refund(self):
        booking = self.book(); first = self.payment(booking)
        self.notify(self.event(first, outcome='Failed'))
        retry = self.payment(booking)
        self.assertNotEqual(first['payment_id'], retry['payment_id'])
        self.assertEqual(self.notify(self.event(first))['result'], 'RefundPending')
        self.assertEqual(server.PAYMENTS.get_payment(retry['payment_id'], self.owner)['state'], 'Cancelled')
        self.assertEqual(self.query('SELECT status FROM bookings')[0][0], 'Cancelled')
        self.assertFalse(server.PAYMENTS.refund(first['payment_id'], self.other)['duplicate'])
        self.assertTrue(server.PAYMENTS.refund(first['payment_id'], self.other)['duplicate'])

    def test_paid_cancel_refund_idempotency(self):
        booking = self.book(); payment = self.payment(booking)
        self.notify(self.event(payment))
        server.cancel_booking(booking['booking_id'], self.owner)
        server.cancel_booking(booking['booking_id'], self.owner)
        self.assertEqual(server.PAYMENTS.get_payment(payment['payment_id'], self.owner)['state'], 'RefundPending')
        server.PAYMENTS.refund(payment['payment_id'], self.other)
        self.assertEqual(self.query('SELECT payment_status FROM bookings')[0][0], 'Refunded')
        self.assertEqual(self.query('SELECT count(*) FROM outbox')[0][0], 4)

    def test_cash_amount_receipt_and_retries(self):
        booking = self.book(payment_id=2)
        body = dict(receipt_reference='DEMO_00000001', amount_minor=150000)
        key = str(uuid.uuid4())
        with self.assertRaises(ApiError): server.PAYMENTS.collect_cash(booking['booking_id'], dict(body, amount_minor=1), key, self.other)
        self.assertFalse(server.PAYMENTS.collect_cash(booking['booking_id'], body, key, self.other)['duplicate'])
        self.assertTrue(server.PAYMENTS.collect_cash(booking['booking_id'], body, key, self.other)['duplicate'])
        with self.assertRaises(ApiError): server.PAYMENTS.collect_cash(booking['booking_id'], dict(body, amount_minor=1), key, self.other)
        self.assertEqual(self.query('SELECT status FROM bookings')[0][0], 'Confirmed')
        self.assertEqual(self.query('SELECT count(*) FROM cash_receipts')[0][0], 1)

    def test_expiry_releases_capacity_and_late_paid_never_confirms(self):
        self.query('UPDATE inventory SET capacity=1 WHERE flight_id=1001')
        booking = self.book(); payment = self.payment(booking)
        self.query("UPDATE bookings SET expires_at=now()-interval '1 second'")
        self.query("UPDATE payment_attempts SET expires_at=now()-interval '1 second'")
        self.book()
        server.PAYMENTS.expire()
        self.assertEqual(self.notify(self.event(payment))['result'], 'RefundPending')
        self.assertEqual(self.query('SELECT status FROM bookings WHERE booking_id=%s', (booking['booking_id'],))[0][0], 'Cancelled')

    def test_concurrent_capacity_and_duplicate_notifications(self):
        self.query('UPDATE inventory SET capacity=1 WHERE flight_id=1001')
        results = []
        def reserve():
            try: self.book(); results.append('ok')
            except ValueError: results.append('full')
        threads = [threading.Thread(target=reserve) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
        self.assertCountEqual(results, ['ok', 'full'])
        booking = {'booking_id': self.query('SELECT booking_id FROM bookings')[0][0]}
        event = self.event(self.payment(booking)); results.clear()
        def paid(): results.append(self.notify(event)['duplicate'])
        threads = [threading.Thread(target=paid) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
        self.assertCountEqual(results, [False, True])
        self.assertEqual(self.query('SELECT count(*) FROM outbox')[0][0], 2)

    def test_kafka_failure_durable_and_payment_payload(self):
        self.book()
        producer = Mock(); producer.send.side_effect = RuntimeError('offline')
        with self.assertRaises(RuntimeError): server.dispatch_once(producer)
        self.assertEqual(self.query('SELECT count(*) FROM outbox WHERE delivered_at IS NULL')[0][0], 1)
        producer.send.side_effect = None
        producer.send.return_value.get.return_value.offset = 12
        self.assertTrue(server.dispatch_once(producer))
        self.assertFalse(server.dispatch_once(producer))
        payload = self.query('SELECT payload FROM outbox')[0][0]
        self.assertEqual((payload['payment_state'], payload['payment_method'], payload['payment_mode']), ('Pending', 'Card', 'sandbox'))
        self.assertNotIn('owner_session', payload)

    def test_http_session_csrf_cashier_and_sandbox_checkout(self):
        http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=http.serve_forever, daemon=True); thread.start()
        base = 'http://127.0.0.1:' + str(http.server_port)
        try:
            with urlopen(base + '/api/session') as response:
                session = json.load(response); cookie = response.headers['Set-Cookie'].split(';')[0]
                self.assertIn('HttpOnly', response.headers['Set-Cookie'])
            headers = {'Content-Type':'application/json', 'X-Portal-Request':'1', 'Cookie':cookie,
                       'X-CSRF-Token':session['csrf_token'], 'Idempotency-Key':str(uuid.uuid4())}
            def post(path, body, override=None):
                return urlopen(Request(base+path, data=json.dumps(body).encode(), headers=dict(headers, **(override or {}))))
            for override in ({'X-CSRF-Token':''}, {'Origin':'https://untrusted.example'}):
                with self.assertRaises(HTTPError) as error: post('/api/bookings', self.body, override)
                self.assertEqual(error.exception.code, 403)
            with post('/api/bookings', self.body) as response:
                booking = json.load(response)['booking']; self.assertEqual(response.status, 201)
            with post('/api/bookings/'+booking['booking_id']+'/checkout', {}) as response: payment=json.load(response)
            with urlopen(Request(base+payment['checkout_url'], headers={'Cookie':cookie})) as response:
                self.assertIn(b'checkout.js', response.read())
                self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])
            with post('/api/payments/'+payment['payment_id']+'/simulate', {'outcome':'Paid'}) as response:
                self.assertEqual(json.load(response)['result'], 'Paid')
            with self.assertRaises(HTTPError) as error:
                post('/api/cashier/payments/'+payment['payment_id']+'/refund', {})
            self.assertEqual(error.exception.code, 403)
            with post('/api/cashier/login', {'key':server.CASHIER_KEY}) as response:
                elevated=json.load(response); rotated=response.headers['Set-Cookie'].split(';')[0]
            self.assertNotEqual(rotated, cookie)
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(base+'/api/bookings', headers={'Cookie':cookie}))
            self.assertEqual(error.exception.code, 401)
            headers.update({'Cookie':rotated,'X-CSRF-Token':elevated['csrf_token']})
            with post('/api/cashier/logout', {}) as response: self.assertFalse(json.load(response)['is_cashier'])
        finally:
            http.shutdown(); http.server_close(); thread.join()

    def test_rate_limit(self):
        limiter=RateLimiter()
        limiter.check('test', limit=1)
        with self.assertRaises(ApiError) as error: limiter.check('test', limit=1)
        self.assertEqual(error.exception.status, 429)

    def test_international_server_pricing_and_departure_timezone(self):
        booking=self.book(flight_id=2001)
        self.assertEqual(server.Decimal(booking['fare']),server.price_for(2001,9001))
        flight=next(f for f in server.catalog()['flight'] if f['flight_id']=='2001')
        self.assertEqual(flight['departure_timezone'],'Europe/London')
        payment=self.payment(booking)
        self.assertEqual(payment['amount_minor'],int(server.price_for(2001,9001)*100))
        self.notify(self.event(payment))
        self.assertEqual(self.query('SELECT status FROM bookings')[0][0],'Confirmed')


if __name__ == '__main__': unittest.main(verbosity=2)
