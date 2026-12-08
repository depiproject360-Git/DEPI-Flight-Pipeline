"""Stage only operational CSVs and two labelled synthetic benchmark CSVs."""
from pathlib import Path
import csv
import os
import shutil

ROOT = Path(__file__).resolve().parents[2]
NAMES = ('dim_airport', 'dim_date', 'dim_flight', 'dim_passenger', 'dim_payment', 'dim_ticket', 'dim_weather', 'fact_booking')


def main():
    source = ROOT / 'outputs/analytics'
    destination = ROOT / 'outputs/powerbi_cloud'
    paths = [Path(name + '.csv') for name in NAMES]
    paths += [Path('scale_powerbi/scale_gold.csv'), Path('global_powerbi/global_gold.csv')]
    for relative in paths:
        path = source / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'Missing regular export: {relative}')
        with path.open(encoding='utf-8-sig', newline='') as stream:
            if not next(csv.reader(stream), None):
                raise ValueError(f'Missing CSV header: {relative}')
    for relative in paths:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.pending')
        shutil.copyfile(source / relative, temporary)
        os.replace(temporary, target)
    print(f'Staged {len(paths)} approved CSV exports; benchmark pages remain separate.')


if __name__ == '__main__':
    main()
