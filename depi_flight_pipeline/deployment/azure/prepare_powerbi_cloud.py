"""Create a separate PBIP using authenticated HTTPS CSVs; preserve Desktop sources."""
import argparse
from pathlib import Path
import shutil
import re
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    host = args.host
    if not re.fullmatch(r'[a-z0-9][a-z0-9.-]+', host) or urlsplit('https://' + host).hostname != host:
        raise ValueError('Use the HTTPS DNS hostname only')
    source = Path(__file__).resolve().parents[2] / 'powerbi'
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    for name in ('FlightAnalytics.Report', 'FlightAnalytics.SemanticModel'):
        shutil.copytree(source / name, output / name, ignore=shutil.ignore_patterns('.pbi', '.platform'))
    shutil.copy2(source / 'FlightAnalytics.pbip', output / 'FlightAnalytics.pbip')
    model = output / 'FlightAnalytics.SemanticModel/definition'
    expression = model / 'expressions.tmdl'
    expression.write_text(f'expression AnalyticsFolder = "https://{host}/analytics/" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n', encoding='utf-8')
    count = 0
    for table in (model / 'tables').glob('*.tmdl'):
        text = table.read_text(encoding='utf-8-sig')
        text, matches = re.subn(r'File\.Contents\(AnalyticsFolder & "([^"]+)"\)', r'Web.Contents(AnalyticsFolder, [RelativePath="\1"])', text)
        table.write_text(text, encoding='utf-8')
        count += matches
    if count != 10:
        raise ValueError(f'Expected ten CSV imports, got {count}')
    print(f'Prepared {count} HTTPS imports in {output}; refresh and publish in Desktop after signing in.')


if __name__ == '__main__':
    main()
