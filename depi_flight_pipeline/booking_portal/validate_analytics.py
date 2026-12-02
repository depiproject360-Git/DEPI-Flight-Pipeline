"""Reconcile the sandbox card/cash smoke bookings after an analytics refresh."""
import argparse
from contextlib import closing
from decimal import Decimal
import psycopg2
from psycopg2.extras import RealDictCursor
from server import DB

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--confirmed',type=int,required=True)
    parser.add_argument('--cancelled',type=int,required=True)
    args=parser.parse_args()
    with closing(psycopg2.connect(**dict(DB,dbname='flight_analytics'))) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute('''SELECT booking_id,booking_status,fare_amount,collected_amount_egp,
           cancelled_count,details_complete,payment_state,transaction_payment_method,payment_mode
           FROM analytics.fact_booking
           WHERE source_system='kafka' AND booking_id IN (%s,%s)''',(args.confirmed,args.cancelled))
        found={int(row['booking_id']):dict(row) for row in cur.fetchall()}
        assert set(found)=={args.confirmed,args.cancelled},found
        a,b=found[args.confirmed],found[args.cancelled]
        assert a['booking_status']=='Confirmed' and a['fare_amount']==Decimal('1500.00') and a['collected_amount_egp']==Decimal('1500.00'),a
        assert b['booking_status']=='Cancelled' and b['cancelled_count']==1 and b['collected_amount_egp']==0,b
        assert a['details_complete'] and b['details_complete'],found
        assert (a['payment_state'],a['transaction_payment_method'],a['payment_mode'])==('Paid','Card','sandbox'),a
        assert (b['payment_state'],b['transaction_payment_method'],b['payment_mode'])==('RefundPending','Cash','sandbox'),b
        print('PASS portal HTTP -> outbox -> Kafka -> HDFS/Hive -> Spark -> PostgreSQL: confirmed and cancelled records reconcile',flush=True)
