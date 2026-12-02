"""Boundary cases for the benchmark's independent event-count contract."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'spark_apps/build_scale_dataset.py'
spec = importlib.util.spec_from_file_location('scale_contract', path)
scale = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scale)


class ScaleContractTests(unittest.TestCase):
    def test_partial_update_group(self):
        for rows in [1, 4, 9, 10, 11, 101]:
            updates = len(range(0, rows, 10))
            self.assertEqual(scale.expected_counts(rows),
                             dict(bookings=rows, updates=updates, events=rows + updates))

    def test_invalid_volume(self):
        for rows in [0, -1]:
            with self.assertRaises(ValueError):
                scale.expected_counts(rows)
