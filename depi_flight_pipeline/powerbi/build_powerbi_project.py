"""Generate an editable, schema-based PBIP report over the real mart exports."""
from pathlib import Path
import argparse
import json
import uuid

ROOT=Path(__file__).resolve().parents[1]
BASE='https://developer.microsoft.com/json-schemas/fabric/item/report/definition/'


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def literal(value):
    return {'expr':{'Literal':{'Value':"'"+value.replace("'","''")+"'" if isinstance(value,str) else str(value).lower()}}}


def projection(table, name, measure=False):
    return {'field':{'Measure' if measure else 'Column':{'Expression':{'SourceRef':{'Entity':table}},'Property':name}},
            'queryRef':f'{table}.{name}'}


def build(data_dir):
    out=Path(__file__).resolve().parent
    if (out/'FlightAnalytics.SemanticModel/definition/model.tmdl').exists():
        raise SystemExit('Saved Power BI Desktop TMDL project detected. Reopen FlightAnalytics.pbip; change AnalyticsFolder in Desktop instead of regenerating and overwriting saved edits.')
    contract=json.loads((out/'analytics_contract.json').read_text())
    definitions={table:{'columns':[dict(name=part.strip().split(' ',1)[0],spark_type=part.strip().split(' ',1)[1].replace(';',','))
                                  for part in ddl.split(',')]} for table,ddl in contract.items()}
    manifest=json.loads((data_dir/'manifest.json').read_text()) if (data_dir/'manifest.json').exists() else {'tables':definitions}
    if manifest['tables'].keys()!=definitions.keys(): raise ValueError('Mart table contract differs from report model')
    for table,definition in definitions.items():
        if manifest['tables'][table]['columns']!=definition['columns']:
            raise ValueError(f'Mart schema differs from the report contract: {table}')
    modeldir=out/'FlightAnalytics.SemanticModel'
    reportdir=out/'FlightAnalytics.Report'
    write(out/'FlightAnalytics.pbip',{'version':'1.0','artifacts':[{'report':{'path':'FlightAnalytics.Report'}}],
                                    'settings':{'enableAutoRecovery':True}})
    write(modeldir/'definition.pbism',{'version':'1.0','settings':{}})
    write(reportdir/'definition.pbir',{'version':'4.0','datasetReference':{'byPath':{'path':'../FlightAnalytics.SemanticModel'}}})
    datatype={'string':('string','type text'),'int':('int64','Int64.Type'),'bigint':('int64','Int64.Type'),
              'double':('double','type number'),'decimal(12,2)':('decimal','Currency.Type'),
              'decimal(27,6)':('double','type number'),
              'date':('dateTime','type date'),'timestamp':('dateTime','type datetime'),'boolean':('boolean','type logical')}
    tables=[]
    for name,info in manifest['tables'].items():
        columns=[]; transforms=[]
        for col in info['columns']:
            c=col['name']; dt,mt=datatype[col['spark_type']]
            spec={'name':c,'dataType':dt,'sourceColumn':c,'summarizeBy':'none'}
            if col['spark_type']=='date': spec['formatString']='yyyy-MM-dd'
            if col['spark_type']=='timestamp': spec['formatString']='yyyy-MM-dd HH:mm:ss'
            if col['spark_type']=='decimal(12,2)':spec['formatString']='#,0.00'
            if c.endswith('_key') or c in ['raw_payload','event_id','kafka_offset']:spec['isHidden']=True
            columns.append(spec);transforms.append('{"'+c+'", '+mt+'}')
        query=['let',f'    Source = Csv.Document(File.Contents(AnalyticsFolder & "{name}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
               '    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
               '    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),',
               '    Typed = Table.TransformColumnTypes(Nulls, {'+', '.join(transforms)+'}, "en-US")', 'in', '    Typed']
        tables.append({'name':name,'columns':columns,'partitions':[{'name':name,'mode':'import','source':{'type':'m','expression':query}}]})
    measures=[
        ('Bookings','COUNTROWS(fact_booking)','#,0'),
        ('Cancelled Bookings','SUM(fact_booking[cancelled_count])','#,0'),
        ('Cancellation Rate','DIVIDE([Cancelled Bookings], [Bookings])','0.0%'),
        ('Collected EGP','SUM(fact_booking[collected_amount_egp])','#,0.00 "EGP"'),
        ('Weather Coverage','DIVIDE(CALCULATE([Bookings], fact_booking[weather_available] = TRUE()), [Bookings])','0.0%'),
        ('Complete Details','CALCULATE([Bookings], fact_booking[details_complete] = TRUE())','#,0'),
        ('Complete Detail Rate','DIVIDE([Complete Details], [Bookings])','0.0%'),
        ('Average Departure Delay','AVERAGE(fact_booking[departure_delay_minutes])','0.0 "min"'),
        ('On Time Booking Rate','DIVIDE(SUM(fact_booking[on_time_count]), SUM(fact_booking[otp_eligible]))','0.0%'),
        ('Mean Daily Temperature','AVERAGE(dim_weather[temperature_c])','0.0 "C"'),
    ]
    next(t for t in tables if t['name']=='fact_booking')['measures']=[{'name':n,'expression':e,'formatString':f} for n,e,f in measures]
    relations=[('passenger_key','dim_passenger','passenger_key',True),('flight_key','dim_flight','flight_key',True),
               ('ticket_key','dim_ticket','ticket_key',True),('payment_key','dim_payment','payment_key',True),
               ('origin_airport_key','dim_airport','airport_key',True),('destination_airport_key','dim_airport','airport_key',False),
               ('travel_date_key','dim_date','date_key',True),('weather_key','dim_weather','weather_key',True)]
    model={'name':'FlightAnalytics','compatibilityLevel':1567,'model':{'culture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3',
        'sourceQueryCulture':'en-US','tables':tables,'relationships':[{'name':str(uuid.uuid5(uuid.NAMESPACE_URL,'flight/'+f)),
          'fromTable':'fact_booking','fromColumn':f,'toTable':d,'toColumn':p,'isActive':active,
          'crossFilteringBehavior':'oneDirection'} for f,d,p,active in relations],
        'expressions':[{'name':'AnalyticsFolder','kind':'m','expression':'"'+str(data_dir.resolve()).replace('\\','/')+'/" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'}],
        'annotations':[{'name':'PBI_QueryOrder','value':json.dumps(['AnalyticsFolder']+[t['name'] for t in tables])}]}}
    write(modeldir/'model.bim',model)
    definition=reportdir/'definition'
    write(definition/'version.json',{'$schema':BASE+'versionMetadata/1.0.0/schema.json','version':'2.0.0'})
    write(definition/'report.json',{'$schema':BASE+'report/2.0.0/schema.json','themeCollection':{'baseTheme':{'name':'CY24SU06','reportVersionAtImport':'5.55','type':'SharedResources'}}})
    pages=['overview','weather_quality']
    write(definition/'pages/pages.json',{'$schema':BASE+'pagesMetadata/1.0.0/schema.json','pageOrder':pages,'activePageName':'overview'})
    for page,title in [('overview','Flight Booking Overview'),('weather_quality','Weather and Data Quality')]:
        write(definition/f'pages/{page}/page.json',{'$schema':BASE+'page/1.4.0/schema.json','name':page,'displayName':title,
             'displayOption':'FitToPage','height':800,'width':1280})

    def visual(page,name,kind,x,y,w,h,roles,title):
        write(definition/f'pages/{page}/visuals/{name}/visual.json',{
            '$schema':BASE+'visualContainer/2.0.0/schema.json','name':name,
            'position':{'x':x,'y':y,'width':w,'height':h,'z':0,'tabOrder':0},
            'visual':{'visualType':kind,'query':{'queryState':{role:{'projections':items} for role,items in roles.items()}},
                'visualContainerObjects':{'title':[{'properties':{'show':literal(True),'text':literal(title),'fontSize':literal(13)}}]}}})

    def measure(n):return projection('fact_booking',n,True)
    cards=[('bookings','Bookings','Bookings'),('cancellations','Cancellation Rate','Booking cancellation rate'),
           ('revenue','Collected EGP','Collected synthetic fares EGP'),('coverage','Weather Coverage','External weather match rate')]
    for i,(name,m,title) in enumerate(cards):visual('overview',name,'card',20+i*315,20,300,125,{'Values':[measure(m)]},title)
    visual('overview','source_filter','slicer',20,160,605,100,{'Values':[projection('fact_booking','source_system')]},'Source')
    visual('overview','status_filter','slicer',645,160,610,100,{'Values':[projection('fact_booking','booking_status')]},'Booking status')
    visual('overview','carrier','clusteredBarChart',20,280,605,230,{'Category':[projection('dim_flight','carrier_name')],'Y':[measure('Bookings')]},'Bookings by carrier')
    visual('overview','status','donutChart',645,280,610,230,{'Category':[projection('fact_booking','booking_status')],'Y':[measure('Bookings')]},'Booking status mix')
    visual('overview','dates','clusteredColumnChart',20,530,1235,245,{'Category':[projection('dim_date','calendar_date')],'Y':[measure('Bookings')]},'Bookings by travel date in Cairo time')
    for i,(m,title) in enumerate([('Weather Coverage','External weather coverage'),('Complete Detail Rate','Complete booking details'),('On Time Booking Rate','On time eligible booking rate'),('Average Departure Delay','Mean departure delay for completed flight bookings')]):
        visual('weather_quality','quality_card_'+str(i),'card',20+i*315,20,300,130,{'Values':[measure(m)]},title)
    visual('weather_quality','weather_table','tableEx',20,175,1235,300,{'Values':[projection('dim_weather',c) for c in ['airport_code','calendar_date','temperature_c','precipitation_mm','wind_speed_kph','weather_source']]},'Open-Meteo ERA5 daily reanalysis weather')
    visual('weather_quality','booking_table','tableEx',20,495,1235,280,{'Values':[projection('fact_booking',c) for c in ['booking_id','source_system','booking_status','fare_amount','currency','weather_available','details_complete']]},'Booking trace and legacy unknown fields')
    (out/'measures.dax').write_text('\n\n'.join(n+' = '+e for n,e,_ in measures),encoding='utf-8')
    print(f'Generated PBIP with {len(tables)} tables, {len(relations)} relationships and 2 report pages: {out}')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--data-dir',type=Path,default=ROOT/'outputs/analytics')
    build(parser.parse_args().data_dir)
