"""Add a standalone international Gold table/page without rebuilding existing BI."""
from pathlib import Path
import json
from build_powerbi_project import BASE, literal, projection, write

ROOT=Path(__file__).resolve().parent


def main():
    model=ROOT/'FlightAnalytics.SemanticModel/definition'
    table=model/'tables/global_gold.tmdl'
    if table.exists():
        raise SystemExit('Global page already installed; preserve saved Desktop edits.')
    columns=[(n,'string','type text') for n in ('run_id','travel_month','origin_airport_code',
        'destination_airport_code','origin_country','destination_country','origin_region','destination_region','booking_status','currency')]
    columns += [('flight_id','int64','Int64.Type'),('bookings','int64','Int64.Type')]
    columns += [(n,'decimal','Currency.Type') for n in ('total_fares','collected_egp','refunded_egp')]
    text='table global_gold\n'
    for name,expr,fmt in [
        ('Global Bookings','SUM(global_gold[bookings])','#,0'),
        ('Global Collected EGP','SUM(global_gold[collected_egp])','#,0.00 "EGP"'),
        ('Global Refunded EGP','SUM(global_gold[refunded_egp])','#,0.00 "EGP"'),
        ('Global Cancellation Rate','DIVIDE(CALCULATE([Global Bookings],global_gold[booking_status]="Cancelled"),[Global Bookings])','0.0%'),
        ('Global Routes','DISTINCTCOUNT(global_gold[flight_id])','#,0')]:
        text+=f"\n\tmeasure '{name}' = {expr}\n\t\tformatString: {fmt}\n"
    for name,datatype,_ in columns:
        text+=f'\n\tcolumn {name}\n\t\tdataType: {datatype}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {name}\n'
    types=', '.join('{"'+n+'", '+m+'}' for n,_,m in columns)
    query=['let','    Source = Csv.Document(File.Contents(AnalyticsFolder & "global_powerbi/global_gold.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        '    Typed = Table.TransformColumnTypes(Headers, {'+types+'}, "en-US")','in','    Typed']
    text+='\n\tpartition global_gold = m\n\t\tmode: import\n\t\tsource =\n'+'\n'.join('\t\t\t'+line for line in query)+'\n'
    table.write_text(text,encoding='utf-8')
    path=model/'model.tmdl';content=path.read_text(encoding='utf-8')
    if 'ref table global_gold' not in content:
        path.write_text(content+'\nref table global_gold\n',encoding='utf-8')
    pages=ROOT/'FlightAnalytics.Report/definition/pages'
    meta=json.loads((pages/'pages.json').read_text())
    if 'global_bookings' not in meta['pageOrder']:meta['pageOrder'].append('global_bookings')
    write(pages/'pages.json',meta)
    page=pages/'global_bookings'
    write(page/'page.json',{'$schema':BASE+'page/1.4.0/schema.json','name':'global_bookings',
        'displayName':'Global Bookings - Synthetic','displayOption':'FitToPage','height':800,'width':1280})
    def visual(name,kind,x,y,w,h,roles,title):
        write(page/f'visuals/{name}/visual.json',{'$schema':BASE+'visualContainer/2.4.0/schema.json','name':name,
            'position':dict(x=x,y=y,width=w,height=h,z=0,tabOrder=0),
            'visual':{'visualType':kind,'query':{'queryState':{r:{'projections':p} for r,p in roles.items()}},
                'visualContainerObjects':{'title':[{'properties':{'show':literal(True),'text':literal(title)}}]}}})
    p=lambda name,measure=False:projection('global_gold',name,measure)
    for i,(name,title) in enumerate([('Global Bookings','International synthetic bookings'),('Global Collected EGP','Simulated collections EGP'),
        ('Global Refunded EGP','Simulated completed refunds EGP'),('Global Cancellation Rate','Booking cancellations')]):
        visual('global_card_'+str(i),'card',20+315*i,20,300,125,{'Values':[p(name,True)]},title)
    visual('global_run','slicer',20,155,615,90,{'Values':[p('run_id')]},'Validated synthetic run - separate from portal totals')
    visual('global_country','slicer',650,155,605,90,{'Values':[p('destination_country')]},'Destination country')
    visual('global_month','clusteredColumnChart',20,265,610,240,{'Category':[p('travel_month')],'Y':[p('Global Bookings',True)]},'Bookings by travel month')
    visual('global_destinations','clusteredBarChart',650,265,605,240,{'Category':[p('destination_country')],'Y':[p('Global Bookings',True)]},'Destination demand - weighted synthetic distribution')
    visual('global_trace','tableEx',20,525,1235,250,{'Values':[p(c) for c in ('run_id','flight_id','origin_country','destination_country','booking_status','bookings','total_fares')]},'International Gold trace - all fares in scenario EGP')
    print('Global table/page added. Reopen FlightAnalytics.pbip, Refresh and Save.')


if __name__=='__main__':main()
