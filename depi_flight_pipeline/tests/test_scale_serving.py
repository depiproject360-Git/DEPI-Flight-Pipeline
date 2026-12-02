"""Ensure the BI publication gate rejects mismatched aggregate evidence."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from decimal import Decimal
import unittest

spec = importlib.util.spec_from_file_location('scale_publisher', Path(__file__).parents[1] / 'spark_apps/publish_scale_analytics.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ScaleServingTests(unittest.TestCase):
    def test_reconciliation_gate(self):
        rows = [SimpleNamespace(bookings=3, total_fares=Decimal('300.00'), booking_status='Confirmed'),
                SimpleNamespace(bookings=1, total_fares=Decimal('100.00'), booking_status='Cancelled')]
        evidence = dict(rows=4, gold_groups=2, expected_total_fares=400, actual={'cancelled': 1})
        module.validate_gold(rows, evidence)
        for key, bad in [('rows', 5), ('gold_groups', 3), ('expected_total_fares', 401), ('actual', {'cancelled': 0})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                module.validate_gold(rows, {**evidence, key: bad})

    def test_bounded_serving(self):
        with self.assertRaises(ValueError):
            module.validate_gold([], {'gold_groups': 0})
        with self.assertRaises(ValueError):
            module.validate_gold([None] * 10001, {'gold_groups': 10001})
