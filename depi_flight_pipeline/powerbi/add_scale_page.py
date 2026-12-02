"""Add the isolated synthetic scale table/page without rebuilding the saved model."""
import json
from pathlib import Path
from build_powerbi_project import BASE, literal, projection, write

ROOT = Path(__file__).resolve().parent


def main():
    definition = ROOT / 'FlightAnalytics.SemanticModel/definition'
    columns = [('run_id', 'string', 'type text'), ('travel_date', 'dateTime', 'type date'),
               ('flight_id', 'int64', 'Int64.Type'), ('booking_status', 'string', 'type text'),
               ('bookings', 'int64', 'Int64.Type'), ('total_fares', 'decimal', 'Currency.Type')]
    text = 'table scale_gold\n'
    for name, expression, fmt in [
        ('Scale Bookings', 'SUM(scale_gold[bookings])', '#,0'),
        ('Scale Cancelled', 'CALCULATE([Scale Bookings], scale_gold[booking_status] = "Cancelled")', '#,0'),
        ('Scale Cancellation Rate', 'DIVIDE([Scale Cancelled], [Scale Bookings])', '0.0%'),
        ('Scale Total Fares EGP', 'SUM(scale_gold[total_fares])', '#,0.00'),
    ]:
        text += f"\n\tmeasure '{name}' = {expression}\n\t\tformatString: {fmt}\n"
    for name, datatype, _ in columns:
        text += f'\n\tcolumn {name}\n\t\tdataType: {datatype}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {name}\n'
    transforms = ', '.join('{"' + n + '", ' + m + '}' for n, _, m in columns)
    text += '\n\tpartition scale_gold = m\n\t\tmode: import\n\t\tsource =\n'
    query = ['let', '    Source = Csv.Document(File.Contents(AnalyticsFolder & "scale_powerbi/scale_gold.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
             '    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
             '    Typed = Table.TransformColumnTypes(Headers, {' + transforms + '}, "en-US")', 'in', '    Typed']
    text += '\n'.join('\t\t\t' + line for line in query) + '\n'
    (definition / 'tables/scale_gold.tmdl').write_text(text, encoding='utf-8')
    model = definition / 'model.tmdl'
    content = model.read_text(encoding='utf-8')
    if 'ref table scale_gold' not in content:
        model.write_text(content + '\nref table scale_gold\n', encoding='utf-8')
    pages = ROOT / 'FlightAnalytics.Report/definition/pages'
    metadata = json.loads((pages / 'pages.json').read_text())
    if 'big_data_scale' not in metadata['pageOrder']:
        metadata['pageOrder'].append('big_data_scale')
    write(pages / 'pages.json', metadata)
    page = pages / 'big_data_scale'
    write(page / 'page.json', {'$schema': BASE + 'page/1.4.0/schema.json', 'name': 'big_data_scale',
          'displayName': 'Big Data - Synthetic Scale', 'displayOption': 'FitToPage', 'height': 800, 'width': 1280})

    def visual(name, kind, x, y, w, h, roles, title):
        write(page / f'visuals/{name}/visual.json', {'$schema': BASE + 'visualContainer/2.4.0/schema.json',
              'name': name, 'position': dict(x=x, y=y, width=w, height=h, z=0, tabOrder=0),
              'visual': {'visualType': kind, 'query': {'queryState': {r: {'projections': p} for r, p in roles.items()}},
                         'visualContainerObjects': {'title': [{'properties': {'show': literal(True), 'text': literal(title)}}]}}})
    for i, (measure, title) in enumerate([('Scale Bookings', 'Synthetic scale bookings'),
        ('Scale Cancelled', 'Cancelled bookings'), ('Scale Cancellation Rate', 'Cancellation rate'),
        ('Scale Total Fares EGP', 'Total fares EGP - all statuses')]):
        visual('scale_card_' + str(i), 'card', 20 + i * 315, 20, 300, 125,
               {'Values': [projection('scale_gold', measure, True)]}, title)
    visual('run', 'slicer', 20, 160, 1235, 100, {'Values': [projection('scale_gold', 'run_id')]}, 'Validated synthetic run')
    visual('dates', 'clusteredColumnChart', 20, 280, 760, 240,
           {'Category': [projection('scale_gold', 'travel_date')], 'Y': [projection('scale_gold', 'Scale Bookings', True)]}, 'Bookings by date')
    visual('status', 'donutChart', 800, 280, 455, 240,
           {'Category': [projection('scale_gold', 'booking_status')], 'Y': [projection('scale_gold', 'Scale Bookings', True)]}, 'Synthetic booking statuses')
    visual('gold', 'tableEx', 20, 540, 1235, 235,
           {'Values': [projection('scale_gold', c) for c, _, _ in columns]}, 'Gold aggregates - separate from operational booking measures')
    print('Scale table and page added; reopen FlightAnalytics.pbip and Refresh.')


if __name__ == '__main__':
    main()
