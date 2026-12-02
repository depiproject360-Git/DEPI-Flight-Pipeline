"""Exercise real Java reference transformation and reject invalid business data."""
import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[1]
JAVA=os.environ.get('JAVA_EXE','java')


class ReferenceETLTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory()
        self.root=Path(self.temporary.name)
        self.source=self.root/'reference';shutil.copytree(PROJECT/'data',self.source)
        self.output=self.root/'prepared'

    def tearDown(self):self.temporary.cleanup()

    def run_job(self):
        return subprocess.run([JAVA,'-cp',str(PROJECT/'talend/flight_reference_etl.jar'),
                               'FlightReferenceETL',str(self.source),str(self.output)],capture_output=True,text=True)

    def mutate(self, column, value, duplicate=False):
        path=self.source/'booking.csv'
        with path.open(newline='') as stream:reader=csv.DictReader(stream);fields=reader.fieldnames;rows=list(reader)
        rows[0][column]=value
        if duplicate:rows.append(rows[0].copy())
        with path.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)

    def test_seed_has_four_unique_valid_bookings(self):
        result=self.run_job();self.assertEqual(result.returncode,0,result.stderr)
        with (self.output/'booking_prepared.csv').open() as stream:rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),4);self.assertEqual(len({r['booking_id'] for r in rows}),4)
        self.assertEqual(sum(float(r['fare_amount']) for r in rows),7600)

    def test_duplicate_booking_rejected(self):
        self.mutate('booking_id','7001',True)
        self.assertNotEqual(self.run_job().returncode,0)

    def test_orphan_passenger_rejected(self):
        self.mutate('passenger_id','99999')
        self.assertNotEqual(self.run_job().returncode,0)

    def test_negative_fare_rejected(self):
        self.mutate('fare_amount','-10')
        self.assertNotEqual(self.run_job().returncode,0)

    def test_mixed_currency_rejected(self):
        self.mutate('currency','USD')
        self.assertNotEqual(self.run_job().returncode,0)


if __name__=='__main__':unittest.main()
