"""Live local sandbox smoke: creates two synthetic bookings, never charges money."""
import json
import time
import uuid
from urllib.request import Request, urlopen
from security import CASHIER_KEY


def main():
    base='http://localhost:8090'
    with urlopen(base+'/api/session') as response:
        session=json.load(response);cookie=response.headers['Set-Cookie'].split(';')[0]
    def post(path, body, key=None):
        nonlocal session,cookie
        headers={'Content-Type':'application/json','X-Portal-Request':'1','X-CSRF-Token':session['csrf_token'],
                 'Cookie':cookie,'Idempotency-Key':key or str(uuid.uuid4())}
        with urlopen(Request(base+path,data=json.dumps(body).encode(),headers=headers),timeout=20) as response:
            result=json.load(response)
            if response.headers.get('Set-Cookie'): cookie=response.headers['Set-Cookie'].split(';')[0]
            if 'csrf_token' in result: session.update(result)
            return result
    body=dict(flight_id=1004,passenger_id=5001,ticket_id=9001,payment_id=1)
    card=post('/api/bookings',body)['booking']
    payment=post('/api/bookings/'+card['booking_id']+'/checkout',{})
    assert post('/api/payments/'+payment['payment_id']+'/simulate',{'outcome':'Paid'})['result']=='Paid'
    cash=post('/api/bookings',dict(body,payment_id=2))['booking']
    post('/api/cashier/login',{'key':CASHIER_KEY})
    post('/api/cashier/bookings/'+cash['booking_id']+'/collect',dict(amount_minor=150000,receipt_reference='SMOKE_'+uuid.uuid4().hex))
    # Inspect cash Paid before cancellation, so both methods are exercised.
    with urlopen(Request(base+'/api/bookings',headers={'Cookie':cookie})) as response:
        bookings=json.load(response)['bookings']
    assert all(b['status']=='Confirmed' and b['payment_status']=='Paid' for b in bookings if b['booking_id'] in (card['booking_id'],cash['booking_id']))
    post('/api/bookings/'+cash['booking_id']+'/cancel',{})
    for _ in range(40):
        with urlopen(Request(base+'/api/bookings',headers={'Cookie':cookie})) as response: rows=json.load(response)['bookings']
        if all(b['published'] for b in rows): break
        time.sleep(1)
    else: raise RuntimeError('Kafka ACK deadline exceeded')
    print(json.dumps(dict(status='PASS',confirmed=card['booking_id'],cancelled=cash['booking_id'],scope='Local sandbox HTTP and real Kafka ACK; no bank charges')))


if __name__=='__main__':main()
