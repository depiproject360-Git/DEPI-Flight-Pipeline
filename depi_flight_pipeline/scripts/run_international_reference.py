"""Run the existing Studio export on the additional synthetic global reference set."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    reference=Path('/opt/airflow/reference')
    export=Path('/opt/airflow/exports')
    job=Path('/opt/airflow/talend_build/flight_reference_etl')
    with tempfile.TemporaryDirectory(prefix='rahhal_global_reference_') as tmp:
        root=Path(tmp);source=root/'reference';out=root/'out';source.mkdir()
        for name in ('flight','passenger','ticket','payment'):
            lines=(reference/(name+'.csv')).read_text(encoding='utf-8-sig').splitlines()
            extra=reference/('international_'+name+'.csv')
            if extra.exists():lines+=extra.read_text(encoding='utf-8-sig').splitlines()[1:]
            (source/(name+'.csv')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
        shutil.copyfile(reference/'international_booking.csv',source/'booking.csv')
        subprocess.run(['java','-Xms128M','-Xmx512M','-cp','./*:../lib/*',
            'depi_flight.flight_reference_etl_0_1.flight_reference_etl','--context=Default',
            '--context_param','reference_dir='+str(source),'--context_param','output_dir='+str(out)],cwd=job,check=True)
        with (out/'booking_prepared.csv').open() as f:prepared=list(csv.DictReader(f))
        with (source/'booking.csv').open() as f:expected=list(csv.DictReader(f))
        if prepared!=expected or len({r['booking_id'] for r in prepared})!=len(expected):
            raise ValueError('International Studio output does not match its source references')
        audit=json.loads((out/'reference_etl_audit.json').read_text())
        if audit['accepted']!=len(expected) or audit['rejected']!=0:
            raise ValueError('International Studio audit mismatch')
        for source_name,target_name in [('booking_prepared.csv','international_booking_prepared.csv'),
            ('reference_etl_audit.json','international_reference_audit.json')]:
            target=export/target_name;staging=target.with_suffix('.tmp')
            shutil.copyfile(out/source_name,staging);os.replace(staging,target)
        print('VERIFIED INTERNATIONAL STUDIO EXPORT:',len(prepared),'bookings',flush=True)


if __name__=='__main__':main()
