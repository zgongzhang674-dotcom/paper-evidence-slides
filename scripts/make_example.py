#!/usr/bin/env python3
"""Create clearly synthetic inputs and a sample plan. Never official case answers."""
import argparse
import copy
import json
import zipfile
from pathlib import Path
from ooxml import *
from paperdeck import write, crop, fitz_module

def make_template(path, width=13.333333, height=7.5, font='DejaVu Sans'):
    parts = {}
    def put(name, root):
        parts[name] = dump(root)
    def rels(owner, items):
        rr = E.Element(q('rel:Relationships'), nsmap={None: NS['rel']})
        for i, (kind, dest) in enumerate(items, 1):
            sub(rr, 'rel:Relationship', {'Id': f'rId{i}', 'Type': REL + kind, 'Target': relative(owner, dest)})
        put(relpath(owner) if owner else '_rels/.rels', rr)
    pres = E.Element(q('p:presentation'), nsmap={'p': NS['p'], 'a': NS['a'], 'r': NS['r']})
    sub(sub(pres, 'p:sldMasterIdLst'), 'p:sldMasterId', {'id': 2147483648, q('r:id'): 'rId1'})
    sub(sub(pres, 'p:sldIdLst'), 'p:sldId', {'id': 256, q('r:id'): 'rId2'})
    sub(pres, 'p:sldSz', {'cx': round(width * EMU), 'cy': round(height * EMU)})
    sub(pres, 'p:notesSz', {'cx': 6858000, 'cy': 9144000})
    put('ppt/presentation.xml', pres)
    master = E.Element(q('p:sldMaster'), nsmap={'p': NS['p'], 'a': NS['a'], 'r': NS['r']})
    mt = empty_tree(master)
    mt.append(text_shape(2, 'Required example footer', 'METHODS LAB  /  SYNTHETIC EXAMPLE', [0.55, height - 0.4, width - 1.1, 0.23], font=font, size=10, color='68778C'))
    cmap = {'bg1': 'lt1', 'tx1': 'dk1', 'bg2': 'lt2', 'tx2': 'dk2', 'accent1': 'accent1', 'accent2': 'accent2', 'accent3': 'accent3', 'accent4': 'accent4', 'accent5': 'accent5', 'accent6': 'accent6', 'hlink': 'hlink', 'folHlink': 'folHlink'}
    sub(master, 'p:clrMap', cmap)
    sub(sub(master, 'p:sldLayoutIdLst'), 'p:sldLayoutId', {'id': 2147483649, q('r:id'): 'rId1'})
    txstyles = sub(master, 'p:txStyles')
    for tag in ('titleStyle', 'bodyStyle', 'otherStyle'):
        sty = sub(txstyles, 'p:' + tag)
        sub(sub(sty, 'a:lvl1pPr'), 'a:defRPr', {'sz': 2400})
    put('ppt/slideMasters/slideMaster1.xml', master)
    layout = E.Element(q('p:sldLayout'), {'type': 'obj', 'preserve': '1'}, nsmap={'p': NS['p'], 'a': NS['a'], 'r': NS['r']})
    lt = empty_tree(layout)
    layout.find('p:cSld', NS).set('name', 'Academic title and content')
    for sid, name, value, box, size, typ, idx in [(2, 'Title', 'Template title', [0.55, 0.42, width - 1.1, 0.72], 30, 'title', 0), (3, 'Body', 'Template content', [0.55, 1.5, width - 1.1, height - 2.2], 22, 'body', 1)]:
        sp = text_shape(sid, name, value, box, font=font, size=size, bold=typ == 'title')
        sub(sp.find('p:nvSpPr/p:nvPr', NS), 'p:ph', {'type': typ, 'idx': idx})
        lt.append(sp)
    sub(sub(layout, 'p:clrMapOvr'), 'a:masterClrMapping')
    put('ppt/slideLayouts/slideLayout1.xml', layout)
    slide = E.Element(q('p:sld'), nsmap={'p': NS['p'], 'a': NS['a'], 'r': NS['r']})
    st = empty_tree(slide)
    for sp in lt.findall('p:sp', NS):
        st.append(copy.deepcopy(sp))
    sub(sub(slide, 'p:clrMapOvr'), 'a:masterClrMapping')
    put('ppt/slides/slide1.xml', slide)
    theme = E.Element(q('a:theme'), {'name': 'Synthetic academic template'}, nsmap={'a': NS['a']})
    te = sub(theme, 'a:themeElements')
    colors = sub(te, 'a:clrScheme', {'name': 'Academic'})
    palette = ['172B4D', 'FFFFFF', '47566B', 'EEF3F8', '2563A6', '00A79D', 'B86B36', '8D6CAB', '7D9D58', 'A66B79', '0563C1', '954F72']
    for tag, color in zip(['dk1','lt1','dk2','lt2','accent1','accent2','accent3','accent4','accent5','accent6','hlink','folHlink'], palette):
        sub(sub(colors, 'a:' + tag), 'a:srgbClr', {'val': color})
    fs = sub(te, 'a:fontScheme', {'name': 'Academic'})
    for tag in ('majorFont', 'minorFont'):
        ff = sub(fs, 'a:' + tag)
        for ft in ('latin', 'ea', 'cs'):
            sub(ff, 'a:' + ft, {'typeface': font})
    fmt = sub(te, 'a:fmtScheme', {'name': 'Academic'})
    fills = sub(fmt, 'a:fillStyleLst')
    for _ in range(3):
        sub(sub(fills, 'a:solidFill'), 'a:schemeClr', {'val': 'phClr'})
    lines = sub(fmt, 'a:lnStyleLst')
    for w in (12700, 25400, 38100):
        ln = sub(lines, 'a:ln', {'w': w})
        sub(sub(ln, 'a:solidFill'), 'a:schemeClr', {'val': 'phClr'})
        sub(ln, 'a:prstDash', {'val': 'solid'})
    eff = sub(fmt, 'a:effectStyleLst')
    for _ in range(3):
        sub(sub(eff, 'a:effectStyle'), 'a:effectLst')
    bg = sub(fmt, 'a:bgFillStyleLst')
    for _ in range(3):
        sub(sub(bg, 'a:solidFill'), 'a:schemeClr', {'val': 'phClr'})
    put('ppt/theme/theme1.xml', theme)
    rels('', [('officeDocument', 'ppt/presentation.xml')])
    rels('ppt/presentation.xml', [('slideMaster', 'ppt/slideMasters/slideMaster1.xml'), ('slide', 'ppt/slides/slide1.xml')])
    rels('ppt/slideMasters/slideMaster1.xml', [('slideLayout', 'ppt/slideLayouts/slideLayout1.xml'), ('theme', 'ppt/theme/theme1.xml')])
    rels('ppt/slideLayouts/slideLayout1.xml', [('slideMaster', 'ppt/slideMasters/slideMaster1.xml')])
    rels('ppt/slides/slide1.xml', [('slideLayout', 'ppt/slideLayouts/slideLayout1.xml')])
    ct = E.Element(q('ct:Types'), nsmap={None: NS['ct']})
    sub(ct, 'ct:Default', {'Extension': 'rels', 'ContentType': 'application/vnd.openxmlformats-package.relationships+xml'})
    sub(ct, 'ct:Default', {'Extension': 'xml', 'ContentType': 'application/xml'})
    for part, kind in [('ppt/presentation.xml','presentationml.presentation.main+xml'), ('ppt/slideMasters/slideMaster1.xml','presentationml.slideMaster+xml'), ('ppt/slideLayouts/slideLayout1.xml','presentationml.slideLayout+xml'), ('ppt/slides/slide1.xml','presentationml.slide+xml'), ('ppt/theme/theme1.xml','theme+xml')]:
        sub(ct, 'ct:Override', {'PartName': '/' + part, 'ContentType': CONTENT + kind})
    put('[Content_Types].xml', ct)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)

def make_example(out):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    make_template(out / 'template.pptx')
    f = fitz_module()
    doc = f.open()
    pages = [
        ['ILLUSTRATIVE STUDY - SYNTHETIC DATA', 'Question: Can buffer sharing reduce simulated pipeline latency?', 'Method: Paired runs compare separate buffers with shared buffers.', 'Both configurations use the same workload in 12 simulated trials.', 'Figure 1. The buffer-sharing design is a schematic, not an observation.'],
        ['ILLUSTRATIVE STUDY - SYNTHETIC DATA', 'Results: Mean latency was 18.4 ms with separate buffers and 15.1 ms with shared buffers.', 'Table 1. Separate buffers: 18.4 ms. Shared buffers: 15.1 ms.', 'No confidence intervals or significance tests were supplied.', 'Figure 2. Simulated mean latency; lower is faster.'],
        ['ILLUSTRATIVE STUDY - SYNTHETIC DATA', 'Limitations: Only one synthetic workload was evaluated.', 'These results do not establish a benefit on physical hardware.', 'No energy measurements were collected.', 'Conclusion: Shared buffers had lower mean latency in this simulation.']
    ]
    for rows in pages:
        page = doc.new_page(width=612, height=792)
        for i, line in enumerate(rows):
            page.insert_textbox(f.Rect(36, 35 + i*55, 576, 90 + i*55), line, fontsize=12 if i else 16)
    page = doc[1]
    page.draw_line(f.Point(100, 560), f.Point(520, 560), color=(0.2,0.2,0.2))
    for x, height, label, value in [(180,184,'Separate buffers','18.4 ms'),(360,151,'Shared buffers','15.1 ms')]:
        page.draw_rect(f.Rect(x,560-height,x+90,560), color=(0.15,0.4,0.65), fill=(0.15,0.4,0.65))
        page.insert_text((x,540-height), value, fontsize=13)
        page.insert_text((x-10,585), label, fontsize=12)
    page.insert_text((100,330), 'Figure 2. Mean latency (ms), synthetic simulation', fontsize=13)
    doc.save(out / 'paper.pdf')
    doc.close()
    crop(out / 'paper.pdf', 2, [85,310,535,610], out / 'figure2.png')
    evidence = [
        {'id':'E1','source_id':'P','page':1,'locator':'Question and Method','quote':'Question: Can buffer sharing reduce simulated pipeline latency?'},
        {'id':'E2','source_id':'P','page':1,'locator':'Method','quote':'Both configurations use the same workload in 12 simulated trials.'},
        {'id':'E3','source_id':'P','page':2,'locator':'Table 1 and Figure 2','quote':'Table 1. Separate buffers: 18.4 ms. Shared buffers: 15.1 ms.','bbox_points':[85,310,535,610]},
        {'id':'E4','source_id':'P','page':3,'locator':'Limitations','quote':'These results do not establish a benefit on physical hardware.'},
        {'id':'E5','source_id':'P','page':2,'locator':'Results caveat','quote':'No confidence intervals or significance tests were supplied.'}
    ]
    def slide(role, claim, refs, notes, elements, transition=''):
        return {'source_slide':1,'role':role,'claim':claim,'evidence':refs,'replace':[{'id':2,'text':claim}], 'remove':[3], 'elements':elements,'notes':notes,'transition':transition,'uncertainty':[]}
    def txt(value, box, size=24):
        return {'type':'text','text':value,'box':box,'size':size}
    slides = [
        slide('cover','Latency in a simulated pipeline',['E1'], 'Introduce the question as a demonstration using invented data. No real system was measured.', [txt('A controlled comparison of buffer designs',[0.55,2.1,11.8,0.8],28),txt('Illustrative example with synthetic data',[0.55,3.4,11.8,0.6],22)], 'First establish which comparison the simulation makes.'),
        slide('problem','Can buffer sharing reduce latency?',['E1'], 'Define latency as elapsed processing time. The question concerns the supplied synthetic workload only.', [txt('Compare separate buffers with shared buffers',[0.55,1.8,11.8,0.8],26),txt('Keep the workload fixed to interpret the comparison',[0.55,3.2,11.8,0.8],24)], 'The paired design holds the workload constant.'),
        slide('method','Both designs use the same workload',['E2'], 'Explain that pairing refers to the simulation setup. The source does not provide individual trial measurements.', [txt('12 simulated trials',[0.55,1.8,11.8,0.8],30),txt('Paired runs compare separate and shared buffers',[0.55,3.1,11.8,0.9],24)], 'Now compare the reported means without claiming significance.'),
        slide('results','Shared buffers have lower simulated latency',['E3','E5'], 'Read the unit before the values. These are means without intervals, so the comparison does not establish statistical significance.', [{'type':'table','name':'Table 1','evidence':'E3','box':[0.55,2.0,5.3,1.8],'widths':[3.6,1.7],'size':19,'rows':[['Configuration','Mean (ms)'],['Separate buffers','18.4'],['Shared buffers','15.1']]},{'type':'image','evidence':'E3','path':'figure2.png','box':[6.3,1.55,6.3,3.9],'alt':'Original synthetic Figure 2 with both bars and units'},txt('Intervals and significance tests are unavailable',[0.55,5.8,11.8,0.5],19)], 'Separate what this example shows from what remains untested.'),
        slide('limitations','The result applies to this simulation',['E4','E5'], 'A hardware claim would need a separate experiment. Energy and uncertainty estimates are also unavailable in the source.', [txt('Physical hardware benefit remains untested',[0.55,1.8,11.8,0.9],27),txt('No confidence intervals or significance tests supplied',[0.55,3.3,11.8,0.9],23)], 'Close by naming the boundary of the evidence.')
    ]
    slides[2]['facts'] = [{'display':'12','evidence':'E2'}]
    slides[3]['facts'] = [{'display':'18.4','evidence':'E3'},{'display':'15.1','evidence':'E3'}]
    plan = {'case_id':'synthetic-demo-not-official','template':'template.pptx','mode':'new','style':{'font':'DejaVu Sans'},'constraints':{'exact_slides':5,'talk_minutes':4},'sources':[{'id':'P','path':'paper.pdf','kind':'synthetic_pdf'}],'evidence':evidence,'slides':slides,'uncertainty':['Synthetic demonstration only; not an organizer case or benchmark.']}
    write(out / 'plan.json', plan)
    write(out / 'case.json', {'case_id':plan['case_id'],'task':'Make a five-slide academic talk from the actual synthetic PDF and template. Preserve the footer.','output_contract':{'presentation':'Editable PPTX path','evidence_map':'Page evidence map path','rendered_previews':'Actual PDF and PNG paths','status':'Execution status','sources':'Source records','uncertainty':'Limitations','change_records':'Changes'}})
    print(json.dumps({'example_inputs':str(out),'plan':str(out / 'plan.json'),'official_case':False}))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True)
    make_example(p.parse_args().out)
