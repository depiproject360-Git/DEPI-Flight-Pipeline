"""Generate a Talend Studio import archive with a native tJava component.

The same validated Java method is embedded in the component, with no custom jars.
Studio import/build is a separate validation step from testing the method in Java.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

folder=Path(__file__).resolve().parent
text=(folder/'FlightReferenceETL.java').read_text()
body=text.split('public static void run(String referenceDir, String outputDir) throws Exception {',1)[1].rsplit('\n    }',1)[0]
imports='import java.nio.file.*;\nimport java.nio.charset.StandardCharsets;\nimport java.util.*;\nimport java.math.BigDecimal;\nimport java.time.Instant;'
code='String referenceDir=context.reference_dir;\nString outputDir=context.output_dir;\n'+body
process=ET.Element('talendfile:ProcessType',{'xmlns:xmi':'http://www.omg.org/XMI','xmlns:talendfile':'platform:/resource/org.talend.model/model/TalendFile.xsd','xmi:version':'2.0','defaultContext':'Default'})
context=ET.SubElement(process,'context',{'confirmationNeeded':'false','name':'Default'})
for name,value in [('reference_dir',str(folder.parent/'data')),('output_dir',str(folder.parent/'outputs/studio_validation'))]:
    ET.SubElement(context,'contextParameter',{'comment':'Local project path','name':name,'prompt':name,'promptNeeded':'false','type':'id_String','value':value.replace('\\','/')})
parameters=ET.SubElement(process,'parameters')
for name in ('IMPLICITCONTEXT_USE_PROJECT_SETTINGS', 'STATANDLOG_USE_PROJECT_SETTINGS', 'IMPLICIT_TCONTEXTLOAD', 'MULTI_THREAD_EXECATION'):
    ET.SubElement(parameters,'elementParameter',{'field':'CHECK','name':name,'value':'false'})
node=ET.SubElement(process,'node',{'componentName':'tJava','componentVersion':'0.102','offsetLabelX':'0','offsetLabelY':'0','posX':'224','posY':'128'})
for field,name,value in [('TEXT','UNIQUE_NAME','tJava_1'),('MEMO_JAVA','IMPORT',imports),('MEMO_JAVA','CODE',code)]:
    ET.SubElement(node,'elementParameter',{'field':field,'name':name,'value':value})
name='flight_reference_etl_0.1'
item=ET.tostring(process,encoding='utf-8',xml_declaration=True)
props=f'''<?xml version="1.0" encoding="UTF-8"?>
<xmi:XMI xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:TalendProperties="http://www.talend.org/properties">
 <TalendProperties:Property xmi:id="_flightProperty" id="_flightJob" label="flight_reference_etl" version="0.1" item="_flightItem" displayName="flight_reference_etl"><author href="../talend.project#_flightAuthor"/></TalendProperties:Property>
 <TalendProperties:ItemState xmi:id="_flightState" path=""/>
 <TalendProperties:ProcessItem xmi:id="_flightItem" property="_flightProperty" state="_flightState"><process href="{name}.item#/"/></TalendProperties:ProcessItem>
</xmi:XMI>'''.encode()
job=folder/'process';job.mkdir(exist_ok=True)
project=b'''<?xml version="1.0" encoding="UTF-8"?>
<xmi:XMI xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:TalendProperties="http://www.talend.org/properties">
 <TalendProperties:Project xmi:id="_flightProject" label="DEPI_FLIGHT" language="java" technicalLabel="DEPI_FLIGHT" local="true" author="_flightAuthor" productVersion="Talend Open Studio for Big Data-8.0.1.20211109_1610" itemsRelationVersion="1.3"/>
 <TalendProperties:User xmi:id="_flightAuthor" login="depi@example.invalid"/>
</xmi:XMI>'''
(folder/'talend.project').write_bytes(project)
(job/f'{name}.item').write_bytes(item)
(job/f'{name}.properties').write_bytes(props)
with zipfile.ZipFile(folder/'flight_reference_etl_import.zip','w',zipfile.ZIP_DEFLATED) as archive:
    archive.writestr('talend.project',project)
    archive.writestr(f'process/{name}.item',item)
    archive.writestr(f'process/{name}.properties',props)
print('Prepared Talend import archive; Studio import/build not yet verified')
