"""Generator safety checks; these do not execute a Power BI model."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / 'powerbi/prepare_directquery.py'
spec = importlib.util.spec_from_file_location('prepare_directquery', MODULE)
dq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dq)


class DirectQueryPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source'
        self.tables = self.source / 'FlightAnalytics.SemanticModel/definition/tables'
        self.tables.mkdir(parents=True)
        report = self.source / 'FlightAnalytics.Report'
        report.mkdir()
        (report / 'definition.pbir').write_text('preserve report')
        (self.source / 'FlightAnalytics.pbip').write_text('preserve project')
        (self.tables.parent / 'expressions.tmdl').write_text('expression AnalyticsFolder = "local/"\n')
        for name in dq.TABLES:
            (self.tables / f'{name}.tmdl').write_text(
                f'table {name}\n\tpartition {name} = m\n\t\tmode: import\n'
                '\t\tsource =\n\t\t\t\told_query\n')
        for name, directory in [('scale_gold', 'scale_powerbi'), ('global_gold', 'global_powerbi')]:
            (self.tables / f'{name}.tmdl').write_text(
                f'File.Contents(AnalyticsFolder & "{directory}/{name}.csv")')

    def test_cloud_conversion_preserves_source_and_report(self):
        original = (self.tables / 'fact_booking.tmdl').read_bytes()
        output = dq.prepare(self.source, self.root / 'result', 'localhost:15432', https_host='demo.example.com')
        self.assertEqual((self.tables / 'fact_booking.tmdl').read_bytes(), original)
        self.assertEqual((output / 'FlightAnalytics.Report/definition.pbir').read_text(), 'preserve report')
        model = output / 'FlightAnalytics.SemanticModel/definition'
        for name in dq.TABLES:
            text = (model / 'tables' / f'{name}.tmdl').read_text()
            self.assertIn('mode: directQuery', text)
            self.assertIn(f'Item="{name}"', text)
        self.assertIn('Web.Contents', (model / 'tables/global_gold.tmdl').read_text())
        with self.assertRaises(FileExistsError):
            dq.prepare(self.source, output, 'other-host')

    def test_unexpected_partition_fails_without_publishing_partial_project(self):
        (self.tables / 'fact_booking.tmdl').write_text('unexpected model layout')
        output = self.root / 'result'
        with self.assertRaises(ValueError):
            dq.prepare(self.source, output, 'localhost:5432')
        self.assertFalse(output.exists())

    def test_rejects_output_inside_source(self):
        with self.assertRaises(ValueError):
            dq.prepare(self.source, self.source / 'nested', 'localhost:5432')


if __name__ == '__main__':
    unittest.main()
