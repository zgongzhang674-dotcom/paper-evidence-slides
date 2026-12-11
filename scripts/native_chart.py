"""Small native column/line charts with an embedded editable XLSX data workbook."""
import io
import math
import zipfile
from ooxml import *

def column(n):
    result = ''
    while n:
        n, r = divmod(n-1, 26)
        result = chr(65+r) + result
    return result

def series_label(name, unit):
    suffix = f' ({unit})' if unit else ''
    return name if not suffix or name.rstrip().endswith(suffix) else name + suffix

def workbook(categories, series, unit, source):
    # Literal, auditable data only. Formulas from an existing workbook are not replaced.
    rows = [['Category'] + [series_label(s['name'], unit) for s in series]]
    rows += [[cat] + [s['values'][i] for s in series] for i, cat in enumerate(categories)]
    rows += [[], ['Source', source]]
    sheet = E.Element(q('s:worksheet'), nsmap={None:NS['s']})
    data = sub(sheet, 's:sheetData')
    for ri, values in enumerate(rows, 1):
        row = sub(data, 's:row', {'r':ri})
        for ci, value in enumerate(values, 1):
            cell = sub(row, 's:c', {'r':f'{column(ci)}{ri}'})
            if isinstance(value, (int,float)):
                sub(cell, 's:v', text=str(value))
            else:
                cell.set('t','inlineStr')
                sub(sub(cell,'s:is'),'s:t',text=str(value))
    book = E.Element(q('s:workbook'), nsmap={None:NS['s'],'r':NS['r']})
    sub(sub(book,'s:sheets'),'s:sheet',{'name':'Data','sheetId':1,q('r:id'):'rId1'})
    rr = E.Element(q('rel:Relationships'),nsmap={None:NS['rel']})
    sub(rr,'rel:Relationship',{'Id':'rId1','Type':REL+'worksheet','Target':'worksheets/sheet1.xml'})
    rootrels = E.Element(q('rel:Relationships'),nsmap={None:NS['rel']})
    sub(rootrels,'rel:Relationship',{'Id':'rId1','Type':REL+'officeDocument','Target':'xl/workbook.xml'})
    ct = E.Element(q('ct:Types'),nsmap={None:NS['ct']})
    sub(ct,'ct:Default',{'Extension':'rels','ContentType':'application/vnd.openxmlformats-package.relationships+xml'})
    sub(ct,'ct:Default',{'Extension':'xml','ContentType':'application/xml'})
    sub(ct,'ct:Override',{'PartName':'/xl/workbook.xml','ContentType':CONTENT+'spreadsheetml.sheet.main+xml'})
    sub(ct,'ct:Override',{'PartName':'/xl/worksheets/sheet1.xml','ContentType':CONTENT+'spreadsheetml.worksheet+xml'})
    parts={'[Content_Types].xml':dump(ct),'_rels/.rels':dump(rootrels),'xl/workbook.xml':dump(book),'xl/_rels/workbook.xml.rels':dump(rr),'xl/worksheets/sheet1.xml':dump(sheet)}
    data = io.BytesIO()
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        for name, blob in sorted(parts.items()):
            zi=zipfile.ZipInfo(name,(2000,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(zi,blob)
    return data.getvalue()

def cached(parent, kind, formula, values):
    ref = sub(parent,'c:'+kind+'Ref')
    sub(ref,'c:f',text=formula)
    cache = sub(ref,'c:'+kind+'Cache')
    if kind=='num':
        sub(cache,'c:formatCode',text='General')
    sub(cache,'c:ptCount',{'val':len(values)})
    for i,value in enumerate(values):
        sub(sub(cache,'c:pt',{'idx':i}),'c:v',text=str(value))

def add_chart(pkg, slidepart, rels, sid, spec, defaults):
    categories, series = spec['categories'], spec['series']
    kind = spec.get('chart_type','column')
    if kind not in ('column','line'):
        raise ValueError('Native chart supports column and categorical line only; use an appropriate tool for scatter/log/interval charts')
    if not categories or not series or any(len(s['values'])!=len(categories) for s in series):
        raise ValueError('Chart categories and series length mismatch')
    for s in series:
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in s['values']):
            raise ValueError('Chart values must be exact finite numbers from the source; missing values are not zero')
    part=pkg.fresh('ppt/charts','chart')
    space=E.Element(q('c:chartSpace'),nsmap={'c':NS['c'],'a':NS['a'],'r':NS['r']})
    sub(space,'c:lang',{'val':'en-US'})
    chart=sub(space,'c:chart')
    sub(chart,'c:autoTitleDeleted',{'val':1})
    plot=sub(chart,'c:plotArea');sub(plot,'c:layout')
    graph=sub(plot,'c:barChart' if kind=='column' else 'c:lineChart')
    if kind=='column':
        sub(graph,'c:barDir',{'val':'col'})
    sub(graph,'c:grouping',{'val':'clustered' if kind=='column' else 'standard'})
    sub(graph,'c:varyColors',{'val':0})
    unit=spec.get('unit','')
    colors=spec.get('colors',['2563A6','00A79D','B86B36','8D6CAB'])
    for idx,s in enumerate(series):
        ser=sub(graph,'c:ser');sub(ser,'c:idx',{'val':idx});sub(ser,'c:order',{'val':idx})
        col=column(idx+2)
        label=series_label(s['name'],unit)
        cached(sub(ser,'c:tx'),'str',f'Data!${col}$1',[label])
        pr=sub(ser,'c:spPr')
        if kind=='column':
            fill(pr,colors[idx%len(colors)])
            sub(sub(pr,'a:ln'),'a:noFill')
        else:
            fill(sub(pr,'a:ln',{'w':25400}),colors[idx%len(colors)])
            marker=sub(ser,'c:marker');sub(marker,'c:symbol',{'val':'circle'});sub(marker,'c:size',{'val':6})
        cached(sub(ser,'c:cat'),'str',f'Data!$A$2:$A${len(categories)+1}',categories)
        cached(sub(ser,'c:val'),'num',f'Data!${col}$2:${col}${len(categories)+1}',s['values'])
        if kind=='line':
            sub(ser,'c:smooth',{'val':0})
    if spec.get('data_labels',True):
        labels=sub(graph,'c:dLbls')
        sub(labels,'c:dLblPos',{'val':'outEnd' if kind=='column' else 't'})
        sub(labels,'c:showLegendKey',{'val':0});sub(labels,'c:showVal',{'val':1});sub(labels,'c:showCatName',{'val':0});sub(labels,'c:showSerName',{'val':0})
    if kind=='column':
        sub(graph,'c:gapWidth',{'val':110});sub(graph,'c:overlap',{'val':0})
    sub(graph,'c:axId',{'val':101});sub(graph,'c:axId',{'val':102})
    for name, aid, cross, position in [('catAx',101,102,'b'),('valAx',102,101,'l')]:
        axis=sub(plot,'c:'+name);sub(axis,'c:axId',{'val':aid})
        scale=sub(axis,'c:scaling');sub(scale,'c:orientation',{'val':'minMax'})
        if name=='valAx' and kind=='column' and all(v>=0 for s in series for v in s['values']):
            sub(scale,'c:min',{'val':0})
        sub(axis,'c:delete',{'val':0});sub(axis,'c:axPos',{'val':position})
        if name=='valAx':
            grid=sub(axis,'c:majorGridlines')
            fill(sub(sub(grid,'c:spPr'),'a:ln',{'w':6350}),'D8DEE7')
            sub(axis,'c:numFmt',{'formatCode':spec.get('axis_number_format','General'),'sourceLinked':0})
        sub(axis,'c:majorTickMark',{'val':'none'});sub(axis,'c:minorTickMark',{'val':'none'});sub(axis,'c:tickLblPos',{'val':'nextTo'})
        sub(axis,'c:crossAx',{'val':cross});sub(axis,'c:crosses',{'val':'autoZero'})
        if name=='catAx':
            sub(axis,'c:auto',{'val':1});sub(axis,'c:lblAlgn',{'val':'ctr'});sub(axis,'c:lblOffset',{'val':100})
        else:
            sub(axis,'c:crossBetween',{'val':'between'})
    legend=sub(chart,'c:legend');sub(legend,'c:legendPos',{'val':'b'});sub(legend,'c:layout');sub(legend,'c:overlay',{'val':0})
    sub(chart,'c:plotVisOnly',{'val':1});sub(chart,'c:dispBlanksAs',{'val':'gap'})
    tx=sub(space,'c:txPr');sub(tx,'a:bodyPr');sub(tx,'a:lstStyle')
    para=sub(tx,'a:p');pp=sub(para,'a:pPr')
    rp=sub(pp,'a:defRPr',{'sz':round(spec.get('size',16)*100)})
    fill(rp,defaults['color'])
    for name in ('latin','ea','cs'):
        sub(rp,'a:'+name,{'typeface':spec.get('font',defaults['font'])})
    sub(para,'a:endParaRPr',{'lang':'en-US'})
    cr=E.Element(q('rel:Relationships'),nsmap={None:NS['rel']})
    book=pkg.fresh('ppt/embeddings','chartData','xlsx')
    pkg.parts[book]=workbook(categories,series,unit,spec.get('source_note',spec['evidence']))
    pkg.content_default('xlsx',CONTENT+'spreadsheetml.sheet')
    rid=pkg.addrel(cr,'package',book,part)
    sub(sub(space,'c:externalData',{q('r:id'):rid}),'c:autoUpdate',{'val':0})
    pkg.parts[part]=dump(space);pkg.parts[relpath(part)]=dump(cr)
    pkg.override(part,'drawingml.chart+xml')
    rid=pkg.addrel(rels,'chart',part,slidepart)
    frame=el('p:graphicFrame');nv=sub(frame,'p:nvGraphicFramePr')
    sub(nv,'p:cNvPr',{'id':sid,'name':spec.get('name','Editable chart')});sub(nv,'p:cNvGraphicFramePr');sub(nv,'p:nvPr')
    xfrm(frame,spec['box'],True)
    gd=sub(sub(frame,'a:graphic'),'a:graphicData',{'uri':NS['c']})
    sub(gd,'c:chart',{q('r:id'):rid})
    return frame
