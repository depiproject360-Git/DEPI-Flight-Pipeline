"""Prepare an independent PostgreSQL DirectQuery PBIP without changing the saved report.

Operational tables query the committed analytics schema. Synthetic benchmark
tables remain imports, optionally from the existing Azure HTTPS export endpoint.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile

TABLES = ('dim_airport', 'dim_passenger', 'dim_flight', 'dim_ticket',
          'dim_payment', 'dim_weather', 'dim_date', 'fact_booking')


def m_text(value):
    if not value or any(ord(c) < 32 for c in value):
        raise ValueError('Connection parameters must be nonempty single-line text')
    return '"' + value.replace('"', '""').replace('#', '#(#)') + '"'


def prepare(source, output, server, database='flight_analytics', https_host=None):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    if source == output or source in output.parents:
        raise ValueError('Output must be outside the source Power BI directory')
    server_literal, database_literal = m_text(server), m_text(database)
    if https_host and not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', https_host):
        raise ValueError('Use a DNS hostname only for --https-host')
    output.parent.mkdir(parents=True, exist_ok=True)
    # Validate and construct off to the side; never leave a partial output PBIP.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / 'project'
        staged.mkdir()
        for name in ('FlightAnalytics.Report', 'FlightAnalytics.SemanticModel'):
            shutil.copytree(source / name, staged / name,
                            ignore=shutil.ignore_patterns('.pbi', '.platform'))
        shutil.copy2(source / 'FlightAnalytics.pbip', staged / 'FlightAnalytics.pbip')
        model = staged / 'FlightAnalytics.SemanticModel' / 'definition'
        expressions = model / 'expressions.tmdl'
        original = expressions.read_text(encoding='utf-8-sig')
        if re.search(r'^expression (PostgresServer|PostgresDatabase)\b', original, re.M):
            raise ValueError('Source is already configured for PostgreSQL')
        if https_host:
            original, count = re.subn(
                r'^(expression AnalyticsFolder = ).*$',
                lambda m: m[1] + m_text(f'https://{https_host}/analytics/') +
                ' meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
                original, flags=re.M)
            if count != 1:
                raise ValueError('Expected one AnalyticsFolder parameter')
        for name, value in [('PostgresServer', server_literal), ('PostgresDatabase', database_literal)]:
            original += (f'\nexpression {name} = {value} meta '
                         '[IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n')
        expressions.write_text(original, encoding='utf-8')
        for name in TABLES:
            table = model / 'tables' / f'{name}.tmdl'
            content = table.read_text(encoding='utf-8-sig')
            # Saved model partitions are terminal blocks; fail rather than delete
            # unexpected additional partitions or annotations after the query.
            pattern = rf'\tpartition {name} = m\r?\n\t\tmode: import\r?\n\t\tsource =\r?\n(?:\t{{3,}}[^\n]*\n|\s*\n)*\Z'
            replacement = (f'\tpartition {name} = m\n\t\tmode: directQuery\n\t\tsource =\n'
                           '\t\t\t\tlet\n'
                           '\t\t\t\t    Source = PostgreSQL.Database(PostgresServer, PostgresDatabase, [CreateNavigationProperties=false]),\n'
                           f'\t\t\t\t    Data = Source{{[Schema="analytics", Item="{name}"]}}[Data]\n'
                           '\t\t\t\tin\n\t\t\t\t    Data\n')
            content, count = re.subn(pattern, lambda _: replacement, content)
            if count != 1:
                raise ValueError(f'Unexpected partition layout: {name}')
            table.write_text(content, encoding='utf-8')
        if https_host:
            for name, relative in [('scale_gold', 'scale_powerbi/scale_gold.csv'),
                                   ('global_gold', 'global_powerbi/global_gold.csv')]:
                table = model / 'tables' / f'{name}.tmdl'
                content = table.read_text(encoding='utf-8-sig')
                content, count = re.subn(
                    rf'File\.Contents\(AnalyticsFolder & "{re.escape(relative)}"\)',
                    lambda _: f'Web.Contents(AnalyticsFolder, [RelativePath="{relative}"])', content)
                if count != 1:
                    raise ValueError(f'Unexpected benchmark source: {name}')
                table.write_text(content, encoding='utf-8')
        (staged / 'directquery_manifest.json').write_text(json.dumps({
            'server': server, 'database': database, 'schema': 'analytics',
            'directquery_tables': list(TABLES), 'import_tables': ['scale_gold', 'global_gold'],
            'status': 'prepared_only_requires_desktop_and_gateway_validation',
            'freshness': 'Last committed analytics DAG publication; not booking event streaming',
        }, indent=2), encoding='utf-8')
        staged.rename(output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--server', required=True, help='Reachable PostgreSQL hostname:port; no credentials')
    parser.add_argument('--database', default='flight_analytics')
    parser.add_argument('--https-host', help='Existing Azure HTTPS hostname for benchmark imports')
    args = parser.parse_args()
    print(prepare(args.source, args.output, args.server, args.database, args.https_host))
