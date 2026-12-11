#!/usr/bin/env python3
"""Evidence-led academic decks: inspect, extract, crop, build, render and audit."""
from __future__ import annotations
import argparse
import copy
import importlib.metadata
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from ooxml import Package, E, NS, REL, EMU, q, sub, el, xml, dump, digest, target, relpath, tree, texts, shape_id, shape_name, geometry, paragraphs, text_shape, diagram_shape, arrow_shape

VERSION = '1.2.0'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def norm(text):
    return re.sub(r'\s+', ' ', str(text)).strip()

def run(cmd, timeout=90, limit=12000):
    p = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=timeout)
    return {'command': cmd, 'returncode': p.returncode, 'stdout': p.stdout[-limit:] if limit else p.stdout, 'stderr': p.stderr[-12000:]}

def fitz_module():
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        import fitz
        return fitz

def doctor():
    report = {'version': VERSION, 'python': sys.version, 'packages': {}, 'tools': {}, 'status': 'ok'}
    for name in ('lxml', 'Pillow', 'PyMuPDF', 'jsonschema'):
        try:
            report['packages'][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            report['packages'][name] = None
    for name in ('soffice', 'libreoffice', 'pdftotext', 'pdftoppm', 'pdfinfo', 'pdffonts', 'fc-list', 'fc-match', 'tesseract'):
        report['tools'][name] = shutil.which(name)
    renderer = report['tools']['soffice'] or report['tools']['libreoffice']
    if renderer:
        report['office_version'] = run([renderer, '--version'], 20)
    if not renderer:
        report['status'] = 'needs_renderer'
    return report

def extract(path, out):
    path, out = Path(path).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = {'source': str(path), 'sha256': digest(path.read_bytes()), 'status': 'ok', 'pages': [], 'warnings': []}
    if path.suffix.lower() != '.pdf':
        txt = path.read_text(encoding='utf-8-sig')
        (out / 'source.txt').write_text(txt, encoding='utf-8')
        result['pages'] = [{'page': None, 'text': 'source.txt', 'lines': len(txt.splitlines())}]
    else:
        try:
            f = fitz_module()
            with f.open(path) as doc:
                if doc.needs_pass:
                    result['status'] = 'encrypted'
                    result['warnings'].append('Password required; do not bypass encryption or infer contents.')
                else:
                    for i, page in enumerate(doc, 1):
                        txt = page.get_text('text', sort=True)
                        name = f'page-{i:03d}.txt'
                        (out / name).write_text(txt, encoding='utf-8')
                        blocks = [{'bbox': list(b[:4]), 'text': b[4]} for b in page.get_text('blocks') if len(b) > 6 and b[6] == 0]
                        rec = {'page': i, 'label': page.get_label(), 'text': name, 'size_points': [page.rect.width, page.rect.height], 'blocks': blocks, 'needs_ocr': len(txt.strip()) < 30}
                        result['pages'].append(rec)
                    if any(p['needs_ocr'] for p in result['pages']):
                        result['warnings'].append('Some pages have sparse text; render and inspect, then use OCR if needed. OCR numbers require visual verification.')
        except ImportError:
            if not shutil.which('pdftotext'):
                raise RuntimeError('Need PyMuPDF or pdftotext for actual PDF extraction')
            r = run(['pdftotext', '-layout', str(path), str(out / 'all.txt')])
            result['extraction_command'] = r
            if r['returncode']:
                result['status'] = 'failed'
            else:
                pages = (out / 'all.txt').read_text(encoding='utf-8').split('\f')
                if pages and not pages[-1].strip():
                    pages.pop()
                for i, txt in enumerate(pages, 1):
                    name = f'page-{i:03d}.txt'
                    (out / name).write_text(txt, encoding='utf-8')
                    result['pages'].append({'page': i, 'text': name, 'needs_ocr': len(txt.strip()) < 30})
    write(out / 'pages.json', result)
    return result

def crop(path, page_number, bbox, out, dpi=180):
    f = fitz_module()
    with f.open(path) as doc:
        if doc.needs_pass:
            raise ValueError('PDF is encrypted')
        page = doc[page_number - 1]
        box = f.Rect(bbox) if bbox else page.rect
        if box.is_empty or not page.rect.contains(box):
            raise ValueError('Crop bbox outside page; coordinates are PDF points, top-left origin')
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        page.get_pixmap(clip=box, dpi=dpi, alpha=False).save(out)
        rec = {'source': str(Path(path).resolve()), 'source_sha256': digest(Path(path).read_bytes()), 'page': page_number, 'bbox_points': list(box), 'dpi': dpi, 'output': str(Path(out).resolve()), 'output_sha256': digest(Path(out).read_bytes()), 'status': 'rendered_not_semantically_verified'}
        write(str(out) + '.source.json', rec)
        return rec

def resolve_plan(path):
    path = Path(path).resolve()
    plan = read(path)
    for src in plan.get('sources', []):
        src['path'] = str((path.parent / src['path']).resolve())
    if 'template' in plan:
        plan['template'] = str((path.parent / plan['template']).resolve())
    for slide in plan.get('slides', []):
        for item in slide.get('elements', []):
            if 'path' in item:
                item['path'] = str((path.parent / item['path']).resolve())
    return plan

def check_evidence(plan):
    errors, warnings, content = [], [], {}
    sources = {s['id']: s for s in plan.get('sources', [])}
    evs = {e['id']: e for e in plan.get('evidence', [])}
    if len(sources) != len(plan.get('sources', [])) or len(evs) != len(plan.get('evidence', [])):
        errors.append('Duplicate source/evidence id')
    if not sources or not evs:
        errors.append('Source and evidence ledgers must be nonempty')
    for sid, src in sources.items():
        p = Path(src['path'])
        if not p.is_file():
            errors.append(f'Missing source: {sid}: {p}')
            continue
        actual = digest(p.read_bytes())
        if src.get('sha256') and src['sha256'] != actual:
            errors.append(f'Source hash changed: {sid}')
        src['sha256'] = actual
        if p.suffix.lower() == '.pdf':
            try:
                f = fitz_module()
                with f.open(p) as doc:
                    if doc.needs_pass:
                        errors.append(f'Encrypted source {sid}')
                        continue
                    # Coordinate sorting can interleave two PDF columns. Both
                    # exact extraction orders still refer to this same page.
                    content[sid] = [(p.get_text('text', sort=True), p.get_text('text', sort=False)) for p in doc]
            except ImportError:
                if shutil.which('pdftotext'):
                    r = run(['pdftotext', '-layout', str(p), '-'], limit=None)
                    if r['returncode']:
                        errors.append(f'Extraction failed {sid}')
                    else:
                        content[sid] = r['stdout'].split('\f')
                else:
                    errors.append(f'Cannot verify PDF source {sid}: install PDF extractor')
        elif p.suffix.lower() in ('.txt', '.md', '.csv', '.json', '.tsv'):
            content[sid] = p.read_text(encoding='utf-8-sig')
        else:
            warnings.append(f'{sid}: source type needs Agent inspection; no automatic text verification')
    for eid, e in evs.items():
        sid = e.get('source_id')
        if sid not in sources:
            errors.append(f'{eid}: unknown source_id')
            continue
        if not e.get('locator'):
            errors.append(f'{eid}: missing figure/table/section locator')
        corpus = content.get(sid)
        if isinstance(corpus, list):
            page = e.get('page')
            if not isinstance(page, int) or not 1 <= page <= len(corpus):
                errors.append(f'{eid}: invalid 1-based PDF page')
                continue
            corpus = corpus[page - 1]
        elif isinstance(corpus, str) and e.get('lines'):
            start, stop = e['lines']
            if start < 1 or stop < start or stop > len(corpus.splitlines()):
                errors.append(f'{eid}: invalid line range')
                continue
            corpus = '\n'.join(corpus.splitlines()[start-1:stop])
        quote = e.get('quote', '')
        variants = corpus if isinstance(corpus, tuple) else (corpus,)
        if quote and corpus is not None and not any(norm(quote) in norm(text) for text in variants):
            errors.append(f'{eid}: quote not found at declared source location; inspect OCR/columns or correct citation')
        if not quote and not e.get('bbox_points'):
            warnings.append(f'{eid}: no quote or crop coordinates; Agent must verify source visually')
    for i, s in enumerate(plan.get('slides', []), 1):
        refs = s.get('evidence', [])
        if not refs or any(e not in evs for e in refs):
            errors.append(f'Slide {i}: missing or unknown evidence IDs')
        if not s.get('claim') or not s.get('role'):
            errors.append(f'Slide {i}: claim and narrative role required')
        if not s.get('notes') and not s.get('keep', False):
            errors.append(f'Slide {i}: presenter notes required')
        for fact in s.get('facts', []):
            e = evs.get(fact.get('evidence'))
            if e is None or fact.get('evidence') not in refs:
                errors.append(f'Slide {i}: fact references uncited evidence')
            elif str(fact.get('source_value', fact.get('display', ''))) not in e.get('quote', ''):
                errors.append(f'Slide {i}: fact value absent from its source quote')
            if fact.get('display') != fact.get('source_value', fact.get('display')) and not fact.get('transform'):
                errors.append(f'Slide {i}: changed numeric display needs explicit transformation')
    return {'errors': errors, 'warnings': warnings, 'scope': 'Mechanical location and quoted-value checks, not scientific entailment.'}

def build(plan_path, out):
    plan = resolve_plan(plan_path)
    check = check_evidence(plan)
    if check['errors']:
        raise ValueError(json.dumps(check, ensure_ascii=False))
    slides = plan.get('slides', [])
    c = plan.get('constraints', {})
    if not slides or (c.get('exact_slides') is not None and len(slides) != c['exact_slides']) or len(slides) > c.get('max_slides', 1000):
        raise ValueError('Slide count violates explicit constraints')
    pkg = Package(plan['template'])
    original = pkg.order()
    default = {'font': 'DejaVu Sans', 'color': '172B4D', **plan.get('style', {})}
    evs = {e['id']: e for e in plan['evidence']}
    source_map = {s['id']: s for s in plan['sources']}
    output_order, mapping, changes = [], [], []
    for i, s in enumerate(slides, 1):
        if s.get('source_slide') and not 1 <= s['source_slide'] <= len(original):
            raise ValueError(f'Slide {i}: invalid source_slide')
        source = original[s['source_slide'] - 1] if s.get('source_slide') else None
        if s.get('keep'):
            if not source:
                raise ValueError('keep requires source_slide')
            output_order.append(source)
            part = source
        else:
            layout = s.get('layout')
            if layout and (layout not in pkg.parts or not layout.startswith('ppt/slideLayouts/')):
                raise ValueError('layout must be an inspected slideLayout part')
            part, root, rels = pkg.new_slide(source=source, layout=layout)
            tr = tree(root)
            for remove_id in s.get('remove', []):
                found = [n for n in tr if shape_id(n) == str(remove_id)]
                if not found:
                    raise ValueError(f'Slide {i}: remove target {remove_id} not found as top-level shape')
                tr.remove(found[0])
            for replace in s.get('replace', []):
                found = [n for n in root.findall('.//p:sp', NS) if shape_id(n) == str(replace['id'])]
                if len(found) != 1:
                    raise ValueError(f'Slide {i}: text shape ID {replace["id"]} not unique/found')
                body = found[0].find('p:txBody', NS)
                if body is None:
                    raise ValueError('replace target is not editable text')
                paragraphs(body, replace['text'], replace.get('font'), replace.get('size'), replace.get('color'), replace.get('bold'), replace.get('bullets', False), preserve=True)
            sid = max([int(n.get('id')) for n in root.findall('.//p:cNvPr', NS)] + [1]) + 1
            for item in s.get('elements', []):
                kind = item['type']
                if kind == 'text':
                    obj = text_shape(sid, item.get('name', 'Body text'), item['text'], item['box'], item.get('font', default['font']), item.get('size', 20), item.get('color', default['color']), item.get('bold', False), item.get('fill'), item.get('bullets', False))
                elif kind in {'shape', 'arrow'}:
                    if item.get('evidence') not in s['evidence']:
                        raise ValueError(f'Slide {i}: diagram node/arrow must cite evidence used on this slide')
                    obj = diagram_shape(sid, item, default) if kind == 'shape' else arrow_shape(sid, item, default)
                elif kind == 'image':
                    if item.get('evidence') not in s['evidence']:
                        raise ValueError(f'Slide {i}: image must cite evidence used on this slide')
                    obj = pkg.image(part, rels, sid, item)
                elif kind == 'table':
                    if item.get('evidence') not in s['evidence']:
                        raise ValueError(f'Slide {i}: table must cite evidence used on this slide')
                    obj = pkg.table(sid, item, default)
                elif kind == 'chart':
                    if item.get('evidence') not in s['evidence']:
                        raise ValueError(f'Slide {i}: chart must cite evidence used on this slide')
                    from native_chart import add_chart
                    obj = add_chart(pkg, part, rels, sid, item, default)
                else:
                    raise ValueError('Unknown element type: ' + kind)
                tr.append(obj)
                sid += 1
            sources = []
            for eid in s['evidence']:
                e = evs[eid]
                src = source_map[e['source_id']]
                sources.append(f'{eid}: {Path(src["path"]).name}; PDF page {e.get("page", "n/a")}; {e["locator"]}; ' + (f'lines {e["lines"]}; ' if e.get('lines') else '') + e.get('quote', 'Visual source, inspect recorded crop'))
            oldnotes = ''
            if source and plan.get('mode') == 'edit':
                np = pkg.relationship(source, 'notesSlide')
                if np:
                    oldnotes = '\n\nOriginal notes (retained for provenance)\n' + texts(xml(pkg.parts[np]))
            note = 'Notes\n' + s['notes'] + '\nTransition\n' + s.get('transition', '') + '\n\nSources\n' + '\n'.join(sources) + '\nUncertainty\n' + '\n'.join(s.get('uncertainty', [])) + oldnotes
            pkg.notes(part, rels, note, font=default['font'])
            pkg.parts[part] = dump(root)
            pkg.parts[relpath(part)] = dump(rels)
            changes.append({'slide': i, 'base_slide': s.get('source_slide'), 'base_layout': layout or pkg.relationship(source, 'slideLayout') if source else layout, 'replaced': [x['id'] for x in s.get('replace', [])], 'removed': s.get('remove', []), 'added_elements': len(s.get('elements', [])), 'reason': s.get('change_reason', 'Organize verified source for specified audience')})
            output_order.append(part)
        mapping.append({'slide': i, 'part': part, 'role': s['role'], 'claim': s['claim'], 'evidence': s['evidence'], 'facts': s.get('facts', []), 'uncertainty': s.get('uncertainty', []), 'preserved': s.get('keep', False)})
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    deck = out / plan.get('deck_name', 'presentation.pptx')
    if deck.parent != out or deck.suffix.lower() != '.pptx':
        raise ValueError('deck_name must be a plain .pptx filename')
    pkg.save(deck, output_order)
    # Keep every inserted image and its crop receipt with the actual output for replay.
    replay = copy.deepcopy(plan)
    for s in replay['slides']:
        for item in s.get('elements', []):
            if item.get('type') == 'image':
                asset = Path(item['path'])
                dest = out / 'assets' / (digest(asset.read_bytes())[:16] + asset.suffix.lower())
                dest.parent.mkdir(parents=True, exist_ok=True)
                if asset.resolve() != dest.resolve():
                    shutil.copyfile(asset, dest)
                receipt = Path(str(asset) + '.source.json')
                if receipt.is_file() and receipt.resolve() != Path(str(dest) + '.source.json').resolve():
                    shutil.copyfile(receipt, str(dest) + '.source.json')
                item['path'] = dest.relative_to(out).as_posix()
    record = {'schema': 'paperdeck-evidence/v1', 'case_id': plan['case_id'], 'source_files': plan['sources'], 'evidence': plan['evidence'], 'slides': mapping, 'template': {'path': plan['template'], 'sha256': digest(Path(plan['template']).read_bytes())}, 'uncertainty': plan.get('uncertainty', []), 'checks': check}
    write(out / 'evidence-map.json', record)
    write(out / 'changes.json', changes)
    write(out / 'build-plan.json', replay)
    write(out / 'build-record.json', {'version': VERSION, 'deck': str(deck), 'deck_sha256': digest(deck.read_bytes()), 'input_plan_sha256': digest(Path(plan_path).read_bytes()), 'status': 'built_pending_render_and_review', 'environment': doctor()})
    (out / 'speaker-notes.md').write_text('\n\n'.join(f'## {i}. {s["claim"]}\n\n{s.get("notes", "Original notes retained in PPTX")}\n\nTransition: {s.get("transition", "")}\nSources: {", ".join(s["evidence"])}' for i, s in enumerate(slides, 1)) + '\n', encoding='utf-8')
    return {'deck': str(deck), 'slides': len(slides), 'status': 'built_pending_render_and_review'}

def render(deck, out):
    deck, out = Path(deck).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    record = {'deck': str(deck), 'deck_sha256': digest(deck.read_bytes()), 'status': 'failed', 'pdf': None, 'pngs': [], 'commands': [], 'visual_review': 'not_performed_by_script'}
    renderer = shutil.which('soffice') or shutil.which('libreoffice')
    if not renderer:
        record['error'] = 'No office renderer. Use provided office-renderer; do not draw a substitute PDF and claim PPTX rendering.'
        write(out / 'render.json', record)
        return record
    try:
        with tempfile.TemporaryDirectory(prefix='office-', dir=out) as tmp:
            tmp = Path(tmp)
            profile = (tmp / 'profile').as_uri()
            cmd = [renderer, '-env:UserInstallation=' + profile, '--headless', '--convert-to', 'pdf:impress_pdf_Export', '--outdir', str(tmp), str(deck)]
            record['commands'].append(run(cmd, 120))
            pdf = tmp / (deck.stem + '.pdf')
            if not pdf.is_file() or pdf.stat().st_size < 100:
                raise RuntimeError('Office produced no PDF; inspect command stderr/stdout')
            dest = out / (deck.stem + '.pdf')
            shutil.copyfile(pdf, dest)
            record['pdf'] = str(dest)
            record['pdf_sha256'] = digest(dest.read_bytes())
            f = fitz_module()
            with f.open(dest) as doc:
                record['page_count'] = len(doc)
                for i, page in enumerate(doc, 1):
                    png = out / f'slide-{i:03d}.png'
                    page.get_pixmap(dpi=110, alpha=False).save(png)
                    record['pngs'].append(str(png))
                record['text_per_page'] = [p.get_text() for p in doc]
            if record['page_count'] != len(Package(deck).order()):
                raise RuntimeError('Rendered page count differs from PPTX; inspect hidden slides and print settings')
            record['status'] = 'rendered'
            record['renderer_version'] = run([renderer, '--version'], 20)
            if shutil.which('pdffonts'):
                record['font_report'] = run(['pdffonts', str(dest)], 20)
    except (Exception,) as exc:
        record['error'] = str(exc)
    write(out / 'render.json', record)
    return record

def audit(deck, plan_path=None, render_path=None):
    pkg = Package(deck)
    info = pkg.inspect()
    report = {'deck': str(Path(deck).resolve()), 'sha256': digest(Path(deck).read_bytes()), 'errors': [], 'warnings': [], 'checks': {}, 'status': 'needs_review', 'scientific_correctness': 'Agent must compare claims and original source; not certified by these checks.'}
    errors, warnings = report['errors'], report['warnings']
    for part, data in pkg.parts.items():
        if part.endswith('.rels'):
            owner = part.replace('/_rels/', '/').removesuffix('.rels') if part != '_rels/.rels' else ''
            for r in xml(data):
                if r.get('TargetMode') != 'External' and target(owner, r.get('Target')) not in pkg.parts:
                    errors.append(f'Broken relationship: {part}: {r.get("Target")}')
    report['checks']['slides'] = len(info['slides'])
    report['checks']['editable_text_shapes'] = 0
    report['checks']['native_tables'] = 0
    report['checks']['native_charts'] = 0
    for slide in info['slides']:
        n = slide['index']
        ids = [x['id'] for x in slide['shapes']]
        if len(ids) != len(set(ids)):
            errors.append(f'Slide {n}: duplicate shape ID')
        root = xml(pkg.parts[slide['part']])
        report['checks']['native_tables'] += len(root.findall('.//a:tbl', NS))
        report['checks']['native_charts'] += len(root.findall('.//c:chart', NS))
        report['checks']['editable_text_shapes'] += len(root.findall('.//p:sp/p:txBody', NS))
        if not slide['notes'].strip():
            warnings.append(f'Slide {n}: missing native notes')
        for shape in slide['shapes']:
            box = shape['box']
            if box and (box[0] < -0.02 or box[1] < -0.02 or box[0]+box[2] > info['size_inches'][0]+0.02 or box[1]+box[3] > info['size_inches'][1]+0.02):
                warnings.append(f'Slide {n}, {shape["name"]}: box exceeds slide, check intentional bleed')
            if shape['type'] == 'sp' and shape['text'] and box and shape['font_sizes']:
                size = max(shape['font_sizes'])
                capacity = max(1, box[2] * 72 / (0.56 * size))
                units = sum(1.8 if ord(c)>255 else 1 for c in shape['text'])
                lines = max(len(shape['text'].splitlines()), math.ceil(units / capacity))
                if lines * size * 1.15 > box[3] * 72:
                    warnings.append(f'Slide {n}, {shape["name"]}: estimated text overflow; inspect actual render')
        if not any(x['text'].strip() for x in slide['shapes']):
            errors.append(f'Slide {n}: no editable slide text')
    if plan_path:
        plan = resolve_plan(plan_path)
        evidence = check_evidence(plan)
        errors.extend(evidence['errors'])
        warnings.extend(evidence['warnings'])
        base = Package(plan['template'])
        stable = [n for n in base.parts if n.startswith(('ppt/slideMasters/', 'ppt/slideLayouts/', 'ppt/theme/'))]
        changed = [n for n in stable if pkg.parts.get(n) != base.parts[n]]
        if changed:
            errors.append('Template master/layout/theme parts changed: ' + ', '.join(changed))
        report['checks']['template_parts_unchanged'] = len(stable) - len(changed)
        if pkg.size() != base.size():
            errors.append('Template slide dimensions changed')
        if len(plan['slides']) != len(info['slides']):
            errors.append('Plan/PPTX slide count mismatch')
        for i, (s, actual) in enumerate(zip(plan['slides'], info['slides']), 1):
            visible = norm('\n'.join(x['text'] for x in actual['shapes']))
            # Chart labels and other Office-rendered text are not slide text boxes.
            # Count only text from a successful render of this exact saved deck.
            # Unrendered chart cache/workbook values alone do not prove visibility.
            if render_path:
                rendered = read(render_path)
                pages = rendered.get('text_per_page', [])
                if rendered.get('status') == 'rendered' and rendered.get('deck_sha256') == report['sha256'] and i <= len(pages):
                    visible += '\n' + norm(pages[i - 1])
            for fact in s.get('facts', []):
                if str(fact['display']) not in visible:
                    errors.append(f'Slide {i}: declared displayed fact absent: {fact["display"]}')
            if s.get('keep'):
                orig = base.order()[s['source_slide']-1]
                if pkg.parts[actual['part']] != base.parts[orig]:
                    errors.append(f'Slide {i}: keep slide changed')
            elif not all(e in actual['notes'] for e in s['evidence']):
                errors.append(f'Slide {i}: source IDs missing from native notes')
    if render_path:
        rr = read(render_path)
        if rr.get('status') != 'rendered' or rr.get('deck_sha256') != report['sha256']:
            errors.append('Missing, failed or stale render of this exact PPTX')
        if rr.get('page_count') != len(info['slides']):
            errors.append('PDF/PPTX page count mismatch')
        for slide, rendered_text in zip(info['slides'], rr.get('text_per_page', [])):
            root = xml(pkg.parts[slide['part']])
            clean = re.sub(r'\s+', '', rendered_text)
            for cell in root.findall('.//a:tbl/a:tr/a:tc', NS):
                value = re.sub(r'\s+', '', texts(cell))
                if value and value not in clean:
                    errors.append(f'Slide {slide["index"]}: native table cell missing in actual PDF text: {value}')
        for path in [rr.get('pdf')] + rr.get('pngs', []):
            if not path or not Path(path).is_file():
                errors.append('Missing rendered artifact: ' + str(path))
    else:
        warnings.append('No render record supplied; actual rendering remains unchecked')
    report['checks']['fonts_requested'] = info['fonts']
    if shutil.which('fc-match'):
        missing = []
        for font in info['fonts']:
            if font.startswith('+'):
                continue
            r = run(['fc-match', '-f', '%{family}', font], 5)
            if font.lower() not in r['stdout'].lower():
                missing.append({'requested': font, 'resolved': r['stdout']})
        report['checks']['font_substitutions'] = missing
        if missing:
            warnings.append('Font substitutions detected (may include unused theme fonts); inspect used CJK/math glyphs and record actual fallback')
    report['status'] = 'failed' if errors else 'mechanical_checks_passed_visual_and_science_review_required'
    return report

def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest='cmd', required=True)
    d = cmd.add_parser('doctor'); d.add_argument('--out')
    i = cmd.add_parser('inspect'); i.add_argument('deck'); i.add_argument('--out', required=True)
    e = cmd.add_parser('extract'); e.add_argument('source'); e.add_argument('--out', required=True)
    c = cmd.add_parser('crop'); c.add_argument('source'); c.add_argument('--page', type=int, required=True); c.add_argument('--bbox', type=float, nargs=4); c.add_argument('--out', required=True); c.add_argument('--dpi', type=int, default=180)
    b = cmd.add_parser('build'); b.add_argument('plan'); b.add_argument('--out', required=True)
    r = cmd.add_parser('render'); r.add_argument('deck'); r.add_argument('--out', required=True)
    a = cmd.add_parser('audit'); a.add_argument('deck'); a.add_argument('--plan'); a.add_argument('--render'); a.add_argument('--out', required=True)
    args = p.parse_args()
    try:
        if args.cmd == 'doctor':
            result = doctor()
        elif args.cmd == 'inspect':
            result = Package(args.deck).inspect()
        elif args.cmd == 'extract':
            result = extract(args.source, args.out)
        elif args.cmd == 'crop':
            result = crop(args.source, args.page, args.bbox, args.out, args.dpi)
        elif args.cmd == 'build':
            result = build(args.plan, args.out)
        elif args.cmd == 'render':
            result = render(args.deck, args.out)
        else:
            result = audit(args.deck, args.plan, args.render)
        if args.cmd in ('doctor', 'inspect', 'audit') and args.out:
            write(args.out, result)
        # Avoid flooding the Agent's context with all extracted paper text.
        print(json.dumps(result if args.cmd in ('build', 'crop', 'doctor') else {k: v for k, v in result.items() if k not in ('pages', 'slides', 'layouts', 'text_per_page', 'commands')}, ensure_ascii=False, indent=2))
        if result.get('status') in ('failed', 'encrypted'):
            return 2
    except Exception as exc:
        print(json.dumps({'status': 'failed', 'error_type': type(exc).__name__, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
