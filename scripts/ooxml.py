"""Template-preserving PresentationML primitives. No model/API service required."""
from __future__ import annotations
import copy
import hashlib
import io
import math
import posixpath
import zipfile
from pathlib import Path
from lxml import etree as E

NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
    'ct': 'http://schemas.openxmlformats.org/package/2006/content-types',
    'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
    's': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
}
EMU = 914400
REL = NS['r'] + '/'
CONTENT = 'application/vnd.openxmlformats-officedocument.'

def q(name):
    prefix, local = name.split(':')
    return '{' + NS[prefix] + '}' + local

def el(name, attrs=None, text=None):
    node = E.Element(q(name), {str(k): str(v) for k, v in (attrs or {}).items()})
    node.text = text
    return node

def sub(parent, name, attrs=None, text=None):
    node = el(name, attrs, text)
    parent.append(node)
    return node

def xml(data):
    return E.fromstring(data, E.XMLParser(resolve_entities=False, no_network=True))

def dump(node):
    return E.tostring(node, encoding='UTF-8', xml_declaration=True, standalone=True)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def relpath(part):
    return posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')

def target(part, relative):
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), relative.lstrip('/'))) if not relative.startswith('/') else relative[1:]

def relative(part, other):
    return posixpath.relpath(other, posixpath.dirname(part))

def texts(node):
    return '\n'.join(''.join(p.itertext()) for p in node.findall('.//a:p', NS))

def shape_id(node):
    n = node.find('.//p:cNvPr', NS)
    return n.get('id') if n is not None else None

def shape_name(node):
    n = node.find('.//p:cNvPr', NS)
    return n.get('name') if n is not None else None

def tree(root):
    return root.find('p:cSld/p:spTree', NS)

def empty_tree(root):
    cs = sub(root, 'p:cSld')
    tr = sub(cs, 'p:spTree')
    nv = sub(tr, 'p:nvGrpSpPr')
    sub(nv, 'p:cNvPr', {'id': 1, 'name': ''})
    sub(nv, 'p:cNvGrpSpPr')
    sub(nv, 'p:nvPr')
    gp = sub(tr, 'p:grpSpPr')
    xf = sub(gp, 'a:xfrm')
    for tag, at in [('off', {'x': 0, 'y': 0}), ('ext', {'cx': 0, 'cy': 0}), ('chOff', {'x': 0, 'y': 0}), ('chExt', {'cx': 0, 'cy': 0})]:
        sub(xf, 'a:' + tag, at)
    return tr

def geometry(shape):
    xf = shape.find('p:spPr/a:xfrm', NS)
    if xf is None:
        xf = shape.find('p:xfrm', NS)
    if xf is None:
        return None
    off, ext = xf.find('a:off', NS), xf.find('a:ext', NS)
    if off is None or ext is None:
        return None
    return [round(int(off.get('x')) / EMU, 5), round(int(off.get('y')) / EMU, 5), round(int(ext.get('cx')) / EMU, 5), round(int(ext.get('cy')) / EMU, 5)]

def xfrm(parent, box, presentation=False):
    if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
        raise ValueError('box must be [x,y,width,height] inches, width/height > 0')
    xf = sub(parent, 'p:xfrm' if presentation else 'a:xfrm')
    sub(xf, 'a:off', {'x': round(box[0] * EMU), 'y': round(box[1] * EMU)})
    sub(xf, 'a:ext', {'cx': round(box[2] * EMU), 'cy': round(box[3] * EMU)})
    return xf

def fill(parent, color):
    if color:
        sub(sub(parent, 'a:solidFill'), 'a:srgbClr', {'val': color.lstrip('#')})
    else:
        sub(parent, 'a:noFill')

def paragraphs(body, value, font=None, size=None, color=None, bold=None, bullets=False, preserve=False):
    seedp = body.find('a:p', NS)
    ppr = copy.deepcopy(seedp.find('a:pPr', NS)) if seedp is not None and seedp.find('a:pPr', NS) is not None else None
    seedr = seedp.find('a:r/a:rPr', NS) if seedp is not None else None
    for p in list(body.findall('a:p', NS)):
        body.remove(p)
    lines = value if isinstance(value, list) else str(value).split('\n')
    for line in lines or ['']:
        p = sub(body, 'a:p')
        pp = copy.deepcopy(ppr) if preserve and ppr is not None else el('a:pPr')
        if bullets:
            for ch in list(pp):
                if E.QName(ch).localname.startswith('bu'):
                    pp.remove(ch)
            pp.set('marL', str(round((size or 20) * 12700)))
            pp.set('indent', str(-round((size or 20) * 6350)))
            sub(pp, 'a:buChar', {'char': '\u2022'})
        elif not preserve:
            sub(pp, 'a:buNone')
        p.append(pp)
        r = sub(p, 'a:r')
        rp = copy.deepcopy(seedr) if preserve and seedr is not None else el('a:rPr')
        for h in rp.findall('a:hlinkClick', NS) + rp.findall('a:hlinkMouseOver', NS):
            rp.remove(h)
        if size is not None:
            rp.set('sz', str(round(size * 100)))
        if bold is not None:
            rp.set('b', '1' if bold else '0')
        if color is not None:
            for ch in list(rp):
                if E.QName(ch).localname.endswith('Fill'):
                    rp.remove(ch)
            fill(rp, color)
        if font:
            for name in ('latin', 'ea', 'cs'):
                old = rp.find('a:' + name, NS)
                if old is not None:
                    rp.remove(old)
                sub(rp, 'a:' + name, {'typeface': font})
        r.append(rp)
        sub(r, 'a:t', text=str(line))
        sub(p, 'a:endParaRPr', {'lang': 'en-US'})

def text_shape(sid, name, value, box, font='DejaVu Sans', size=20, color='172B4D', bold=False, fill_color=None, bullets=False):
    sp = el('p:sp')
    nv = sub(sp, 'p:nvSpPr')
    sub(nv, 'p:cNvPr', {'id': sid, 'name': name})
    sub(nv, 'p:cNvSpPr', {'txBox': 1})
    sub(nv, 'p:nvPr')
    pr = sub(sp, 'p:spPr')
    xfrm(pr, box)
    sub(sub(pr, 'a:prstGeom', {'prst': 'rect'}), 'a:avLst')
    fill(pr, fill_color)
    sub(sub(pr, 'a:ln'), 'a:noFill')
    body = sub(sp, 'p:txBody')
    sub(sub(body, 'a:bodyPr', {'wrap': 'square', 'lIns': 0, 'rIns': 0, 'tIns': 0, 'bIns': 0, 'anchor': 't'}), 'a:noAutofit')
    sub(body, 'a:lstStyle')
    paragraphs(body, value, font, size, color, bold, bullets)
    return sp

def diagram_shape(sid, item, default):
    """Simple editable source-grounded nodes; no automatic scientific layout."""
    kind = item.get('shape', 'rect')
    if kind not in {'rect', 'roundRect', 'ellipse'}:
        raise ValueError('shape must be rect, roundRect or ellipse')
    sp = text_shape(sid, item.get('name', 'Diagram node'), item.get('text', ''), item['box'], item.get('font', default['font']), item.get('size', 20), item.get('color', default['color']), item.get('bold', False), item.get('fill'))
    sp.find('p:spPr/a:prstGeom', NS).set('prst', kind)
    pr = sp.find('p:spPr', NS)
    pr.remove(pr.find('a:ln', NS))
    width = float(item.get('line_width', 1.5))
    if not math.isfinite(width) or width <= 0:
        raise ValueError('line_width must be finite and positive')
    ln = sub(pr, 'a:ln', {'w': round(width * 12700)})
    fill(ln, item.get('line_color', default['color']))
    bp = sp.find('p:txBody/a:bodyPr', NS)
    bp.set('anchor', 'ctr')
    for k in ('lIns', 'rIns', 'tIns', 'bIns'):
        bp.set(k, str(round(0.06 * EMU)))
    for pp in sp.findall('p:txBody/a:p/a:pPr', NS):
        pp.set('algn', 'ctr')
    return sp

def arrow_shape(sid, item, default):
    """Straight editable connector from start to end, in slide inches."""
    start, end = item['start'], item['end']
    if len(start) != 2 or len(end) != 2 or not all(isinstance(v, (int,float)) and math.isfinite(v) for v in [*start,*end]):
        raise ValueError('arrow start/end must be two finite coordinates')
    x1, y1 = start; x2, y2 = end
    if start == end:
        raise ValueError('arrow endpoints must differ')
    width = float(item.get('line_width', 2))
    if not math.isfinite(width) or width <= 0:
        raise ValueError('line_width must be finite and positive')
    sp = el('p:cxnSp')
    nv = sub(sp, 'p:nvCxnSpPr')
    sub(nv, 'p:cNvPr', {'id':sid, 'name':item.get('name', 'Evidence arrow')})
    sub(nv, 'p:cNvCxnSpPr'); sub(nv, 'p:nvPr')
    pr = sub(sp, 'p:spPr')
    xf = sub(pr, 'a:xfrm', {'flipH':'1' if x2<x1 else '0', 'flipV':'1' if y2<y1 else '0'})
    sub(xf, 'a:off', {'x':round(min(x1,x2)*EMU),'y':round(min(y1,y2)*EMU)})
    sub(xf, 'a:ext', {'cx':round(abs(x2-x1)*EMU),'cy':round(abs(y2-y1)*EMU)})
    sub(sub(pr, 'a:prstGeom', {'prst':'line'}), 'a:avLst')
    ln = sub(pr, 'a:ln', {'w':round(width*12700)})
    fill(ln, item.get('color', default['color']))
    sub(ln, 'a:prstDash', {'val':'solid'})
    sub(ln, 'a:headEnd', {'type':'none'})
    sub(ln, 'a:tailEnd', {'type':'triangle' if item.get('arrowhead',True) else 'none'})
    return sp

class Package:
    def __init__(self, path):
        self.path = Path(path).resolve()
        with zipfile.ZipFile(path) as z:
            self.parts = {n: z.read(n) for n in z.namelist()}
        self.ct = xml(self.parts['[Content_Types].xml'])
        self.presentation = xml(self.parts['ppt/presentation.xml'])
        self.prels = self.rels('ppt/presentation.xml')

    def rels(self, part):
        data = self.parts.get(relpath(part))
        return xml(data) if data else E.Element(q('rel:Relationships'), nsmap={None: NS['rel']})

    def relationship(self, part, kind):
        for r in self.rels(part):
            if r.get('Type') == REL + kind and r.get('TargetMode') != 'External':
                return target(part, r.get('Target'))
        return None

    def order(self):
        ids = {r.get('Id'): target('ppt/presentation.xml', r.get('Target')) for r in self.prels if r.get('Type') == REL + 'slide'}
        return [ids[n.get(q('r:id'))] for n in self.presentation.findall('p:sldIdLst/p:sldId', NS)]

    def size(self):
        sz = self.presentation.find('p:sldSz', NS)
        return [int(sz.get(k)) / EMU for k in ('cx', 'cy')]

    def override(self, part, kind):
        for n in self.ct:
            if n.get('PartName') == '/' + part:
                n.set('ContentType', CONTENT + kind)
                return
        sub(self.ct, 'ct:Override', {'PartName': '/' + part, 'ContentType': CONTENT + kind})

    def content_default(self, ext, mime):
        if not any(n.get('Extension') == ext for n in self.ct):
            sub(self.ct, 'ct:Default', {'Extension': ext, 'ContentType': mime})

    def fresh(self, folder, stem, ext='xml'):
        i = 1
        while f'{folder}/{stem}{i}.{ext}' in self.parts:
            i += 1
        return f'{folder}/{stem}{i}.{ext}'

    @staticmethod
    def addrel(rels, kind, dest, source):
        used = {n.get('Id') for n in rels}
        i = 1
        while f'rId{i}' in used:
            i += 1
        rid = f'rId{i}'
        sub(rels, 'rel:Relationship', {'Id': rid, 'Type': REL + kind, 'Target': relative(source, dest)})
        return rid

    def inherit_box(self, part, shape):
        own = geometry(shape)
        if own:
            return own
        ph = shape.find('.//p:ph', NS)
        if ph is None:
            return None
        parent = self.relationship(part, 'slideLayout') or self.relationship(part, 'slideMaster')
        if not parent:
            return None
        candidates = xml(self.parts[parent]).findall('.//p:sp', NS)
        for byidx in (True, False):
            for other in candidates:
                oph = other.find('.//p:ph', NS)
                if oph is None:
                    continue
                match = oph.get('idx', '0') == ph.get('idx', '0') if byidx else oph.get('type', 'obj') == ph.get('type', 'obj')
                if match:
                    found = self.inherit_box(parent, other)
                    if found:
                        return found
        return None

    def inspect(self):
        result = {'path': str(self.path), 'sha256': digest(self.path.read_bytes()), 'size_inches': self.size(), 'slides': [], 'layouts': [], 'fonts': []}
        for kind, paths in [('slides', self.order()), ('layouts', sorted(n for n in self.parts if n.startswith('ppt/slideLayouts/') and n.endswith('.xml')))]:
            for i, part in enumerate(paths, 1):
                root = xml(self.parts[part])
                record = {'index': i, 'part': part, 'name': root.find('p:cSld', NS).get('name'), 'layout': self.relationship(part, 'slideLayout'), 'shapes': []}
                for shape in tree(root):
                    sid = shape_id(shape)
                    if sid is None:
                        continue
                    ph = shape.find('.//p:ph', NS)
                    record['shapes'].append({'id': sid, 'name': shape_name(shape), 'type': E.QName(shape).localname, 'text': texts(shape), 'box': self.inherit_box(part, shape), 'placeholder': dict(ph.attrib) if ph is not None else None, 'font_sizes': sorted(set(float(x.get('sz')) / 100 for x in shape.findall('.//a:rPr', NS) if x.get('sz')))})
                note = self.relationship(part, 'notesSlide')
                record['notes'] = texts(xml(self.parts[note])) if note else ''
                result[kind].append(record)
        result['fonts'] = sorted(set(x.get('typeface') for n, data in self.parts.items() if n.startswith('ppt/') and n.endswith('.xml') for x in xml(data).iter() if x.get('typeface')))
        return result

    def new_slide(self, *, source=None, layout=None):
        part = self.fresh('ppt/slides', 'slide')
        if source:
            root = xml(self.parts[source])
            rels = self.rels(source)
            for r in list(rels):
                if r.get('Type') in (REL + 'notesSlide', REL + 'comments'):
                    rels.remove(r)
            # References stay valid because the new slide is in the same folder.
        elif layout:
            root = E.Element(q('p:sld'), nsmap={'a': NS['a'], 'r': NS['r'], 'p': NS['p']})
            tr = empty_tree(root)
            src = xml(self.parts[layout])
            for shape in tree(src):
                ph = shape.find('.//p:ph', NS)
                if ph is not None and ph.get('type') not in ('dt', 'ftr', 'sldNum'):
                    clone = copy.deepcopy(shape)
                    body = clone.find('p:txBody', NS)
                    if body is not None:
                        paragraphs(body, '', preserve=True)
                    tr.append(clone)
            sub(sub(root, 'p:clrMapOvr'), 'a:masterClrMapping')
            rels = E.Element(q('rel:Relationships'), nsmap={None: NS['rel']})
            self.addrel(rels, 'slideLayout', layout, part)
        else:
            raise ValueError('Use an actual source_slide or layout from inspect')
        self.parts[part] = dump(root)
        self.override(part, 'presentationml.slide+xml')
        return part, root, rels

    def notes(self, slidepart, rels, text, font='DejaVu Sans'):
        part = self.fresh('ppt/notesSlides', 'notesSlide')
        root = E.Element(q('p:notes'), nsmap={'a': NS['a'], 'r': NS['r'], 'p': NS['p']})
        tr = empty_tree(root)
        sp = text_shape(2, 'Speaker notes', text, [0.5, 1, 6.5, 8], font=font, size=12)
        sub(sp.find('p:nvSpPr/p:nvPr', NS), 'p:ph', {'type': 'body', 'idx': 1})
        tr.append(sp)
        sub(sub(root, 'p:clrMapOvr'), 'a:masterClrMapping')
        nr = E.Element(q('rel:Relationships'), nsmap={None: NS['rel']})
        self.addrel(nr, 'slide', slidepart, part)
        masters = sorted(n for n in self.parts if n.startswith('ppt/notesMasters/') and n.endswith('.xml'))
        if masters:
            self.addrel(nr, 'notesMaster', masters[0], part)
        self.parts[part] = dump(root)
        self.parts[relpath(part)] = dump(nr)
        self.override(part, 'presentationml.notesSlide+xml')
        self.addrel(rels, 'notesSlide', part, slidepart)

    def image(self, slidepart, rels, sid, spec):
        path = Path(spec['path'])
        ext = path.suffix.lower().lstrip('.')
        if ext not in ('png', 'jpg', 'jpeg'):
            raise ValueError('Use a faithful PNG/JPEG for paper crops; convert other formats explicitly')
        data = path.read_bytes()
        part = 'ppt/media/evidence-' + digest(data)[:24] + '.' + ext
        self.parts[part] = data
        self.content_default(ext, 'image/png' if ext == 'png' else 'image/jpeg')
        rid = self.addrel(rels, 'image', part, slidepart)
        sp = el('p:pic')
        nv = sub(sp, 'p:nvPicPr')
        sub(nv, 'p:cNvPr', {'id': sid, 'name': spec.get('name', 'Source figure'), 'descr': spec.get('alt', spec.get('evidence', ''))})
        sub(sub(nv, 'p:cNvPicPr'), 'a:picLocks', {'noChangeAspect': 1})
        sub(nv, 'p:nvPr')
        bl = sub(sp, 'p:blipFill')
        sub(bl, 'a:blip', {q('r:embed'): rid})
        sub(sub(bl, 'a:stretch'), 'a:fillRect')
        pr = sub(sp, 'p:spPr')
        # Fit by actual pixel aspect ratio, with no crop or stretching of evidence.
        from PIL import Image
        with Image.open(path) as im:
            iw, ih = im.size
        x, y, w, h = spec['box']
        scale = min(w / iw, h / ih)
        xfrm(pr, [x + (w - iw * scale) / 2, y + (h - ih * scale) / 2, iw * scale, ih * scale])
        sub(sub(pr, 'a:prstGeom', {'prst': 'rect'}), 'a:avLst')
        return sp

    def table(self, sid, spec, defaults):
        rows = spec['rows']
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError('Native table requires rectangular nonempty rows')
        x, y, w, h = spec['box']
        widths = spec.get('widths', [w / len(rows[0])] * len(rows[0]))
        if len(widths) != len(rows[0]) or abs(sum(widths) - w) > 0.01:
            raise ValueError('table widths must sum to box width')
        sp = el('p:graphicFrame')
        nv = sub(sp, 'p:nvGraphicFramePr')
        sub(nv, 'p:cNvPr', {'id': sid, 'name': spec.get('name', 'Editable evidence table')})
        sub(nv, 'p:cNvGraphicFramePr')
        sub(nv, 'p:nvPr')
        xfrm(sp, spec['box'], True)
        gd = sub(sub(sp, 'a:graphic'), 'a:graphicData', {'uri': 'http://schemas.openxmlformats.org/drawingml/2006/table'})
        tbl = sub(gd, 'a:tbl')
        sub(tbl, 'a:tblPr', {'firstRow': 1})
        grid = sub(tbl, 'a:tblGrid')
        for width in widths:
            sub(grid, 'a:gridCol', {'w': round(width * EMU)})
        for idx, row in enumerate(rows):
            tr = sub(tbl, 'a:tr', {'h': round(h / len(rows) * EMU)})
            for value in row:
                tc = sub(tr, 'a:tc')
                tx = sub(tc, 'a:txBody')
                sub(tx, 'a:bodyPr')
                sub(tx, 'a:lstStyle')
                paragraphs(tx, str(value), spec.get('font', defaults['font']), spec.get('size', 18), 'FFFFFF' if idx == 0 else defaults['color'], idx == 0)
                pr = sub(tc, 'a:tcPr', {'marL': 70000, 'marR': 70000, 'marT': 45000, 'marB': 45000, 'anchor': 'ctr'})
                fill(pr, defaults['color'] if idx == 0 else ('EEF3F8' if idx % 2 else 'FFFFFF'))
        return sp

    def save(self, path, order):
        lst = self.presentation.find('p:sldIdLst', NS)
        if lst is None:
            lst = el('p:sldIdLst')
            self.presentation.insert(1, lst)
        for n in list(lst):
            lst.remove(n)
        for r in list(self.prels):
            if r.get('Type') == REL + 'slide':
                self.prels.remove(r)
        for i, part in enumerate(order, 256):
            rid = self.addrel(self.prels, 'slide', part, 'ppt/presentation.xml')
            sub(lst, 'p:sldId', {'id': i, q('r:id'): rid})
        self.override('ppt/presentation.xml', 'presentationml.presentation.main+xml')
        self.parts['ppt/presentation.xml'] = dump(self.presentation)
        self.parts[relpath('ppt/presentation.xml')] = dump(self.prels)
        self.parts['[Content_Types].xml'] = dump(self.ct)
        # Stable ZIP timestamps permit exact rerun comparisons with identical inputs.
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, data in sorted(self.parts.items()):
                zi = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(zi, data)
