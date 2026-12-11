#!/usr/bin/env python3
"""Check the actual case contract without inventing a replacement result schema."""
import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def is_schema(value):
    return isinstance(value, dict) and ('$schema' in value or 'properties' in value and value.get('type', 'object') == 'object')


def inspect_contract(case, case_path):
    original = case.get('output_contract')
    contract = original
    if isinstance(contract, str) and contract.endswith('.json') and not '://' in contract:
        path = (Path(case_path).resolve().parent / contract).resolve()
        if not path.is_relative_to(Path(case_path).resolve().parent):
            return {'mode':'unrecognized','fields':[],'schema':None,'note':'Contract reference leaves the case directory; inspect the provided schema explicitly.'}
        if path.is_file():
            contract = read(path)
    if isinstance(contract, dict) and is_schema(contract.get('schema')):
        contract = contract['schema']
    if is_schema(contract):
        # JSON Schema properties are not implicitly required; conditional and
        # nested requirements are enforced by the original schema validator.
        fields = sorted(set(contract.get('required', [])))
        return {'mode':'json_schema','fields':fields,'schema':contract}
    if isinstance(contract, dict) and isinstance(contract.get('fields'), (dict, list)):
        contract = contract['fields']
    if isinstance(contract, list):
        fields = [f if isinstance(f, str) else f.get('name', f.get('field')) if isinstance(f,dict) else None for f in contract]
        if all(isinstance(f,str) and f for f in fields):
            return {'mode':'field_inventory','fields':fields,'schema':None}
    if isinstance(contract, dict) and contract and all(isinstance(k,str) and isinstance(v,(str,dict,list)) for k,v in contract.items()):
        # Descriptive field maps have no machine-verifiable type/meaning schema.
        return {'mode':'field_inventory','fields':list(contract),'schema':None}
    return {'mode':'unrecognized','fields':[],'schema':None,'note':'Read the original output_contract and verify its field meanings manually.'}


ARTIFACT_KEYS = {'path','file_path','pptx','pdf','png','pngs','slide_pngs','deck','presentation_path','pptx_path','pdf_path','preview_path','evidence_map','evidence_map_path','speaker_notes','speaker_notes_path','render_record','review_path','change_record','changes_path','audit_path'}


def strings(value, trail=()):
    if isinstance(value, dict):
        for k,v in value.items():
            yield from strings(v, trail+(str(k),))
    elif isinstance(value,list):
        for i,v in enumerate(value):
            yield from strings(v,trail+(str(i),))
    elif isinstance(value,str):
        yield trail,value


def check(case_path, result_path, output_dir=None):
    case_path, result_path = Path(case_path).resolve(), Path(result_path).resolve()
    case, result = read(case_path), read(result_path)
    contract = inspect_contract(case,case_path)
    output = Path(output_dir).resolve() if output_dir else result_path.parent
    report = {'case':str(case_path),'result':str(result_path),'case_sha256':hashlib.sha256(case_path.read_bytes()).hexdigest(),'result_sha256':hashlib.sha256(result_path.read_bytes()).hexdigest(),'contract_mode':contract['mode'],'declared_fields':contract['fields'],'errors':[],'warnings':[],'checked_artifacts':[],'scope':'Field/schema/path checks only. Scientific quality, truthful completion and rendered appearance require review.'}
    errors, warnings = report['errors'],report['warnings']
    if not result_path.is_relative_to(output):
        errors.append('The result JSON is outside the declared output directory.')
    if not isinstance(result,dict):
        errors.append('The case result must be a JSON object.')
        report['status']='failed'
        return report
    if 'case_id' not in case:
        warnings.append('The actual case has no case_id key; verify its input identifier explicitly.')
    elif result.get('case_id') != case['case_id']:
        errors.append('Result case_id does not match the actual input case_id.')
    missing = [f for f in contract['fields'] if f not in result]
    if missing:
        errors.append('Missing original output_contract fields: '+', '.join(missing))
    schema = contract['schema']
    if schema is not None:
        try:
            from jsonschema import validators, FormatChecker
            from referencing import Registry
            validator = validators.validator_for(schema)
            validator.check_schema(schema)
            # Local # references work. Do not silently fetch remote schemas.
            instance = validator(schema,format_checker=FormatChecker(),registry=Registry())
            for issue in instance.iter_errors(result):
                loc = '/'+ '/'.join(map(str,issue.absolute_path))
                errors.append('Schema '+loc+': '+issue.message)
        except ImportError:
            warnings.append('jsonschema is unavailable; install declared dependencies or perform schema validation with an available validator.')
        except Exception as exc:
            errors.append('Schema could not be checked: '+type(exc).__name__+': '+str(exc))
    else:
        warnings.append('Only field presence was checked. Verify all nested types, meanings and completion rules against the original descriptive contract.')
        if contract.get('note'):
            warnings.append(contract['note'])
    for trail,value in strings(result):
        if not value or '://' in value or '\n' in value:
            continue
        key = next((k.lower() for k in reversed(trail) if not k.isdigit()),'')
        if any(k.lower().startswith(('source','input')) for k in trail):
            continue
        candidate = Path(value)
        absolute = candidate.is_absolute()
        resolved = candidate.resolve() if absolute else (output/candidate).resolve()
        inside = resolved.is_relative_to(output)
        # Explicit output paths are unambiguous. Generic prose is never treated
        # as a pathname merely because it mentions a file extension.
        if not (absolute and inside or key in ARTIFACT_KEYS and (absolute or candidate.suffix.lower() in {'.pptx','.pdf','.png','.jpg','.jpeg','.json','.md','.txt','.csv'})):
            continue
        loc = '/'+ '/'.join(trail)
        if not inside:
            errors.append(loc+': deliverable path is outside the declared output directory: '+value)
            continue
        exists = resolved.is_file()
        report['checked_artifacts'].append({'field':loc,'path':str(resolved),'exists':exists})
        if not exists:
            errors.append(loc+': output file does not exist: '+value)
        elif resolved.stat().st_size == 0:
            errors.append(loc+': output file is empty: '+value)
    if not report['checked_artifacts']:
        warnings.append('No unambiguous artifact paths were found; inspect the contract and file paths manually.')
    report['status'] = 'failed' if errors else 'needs_manual_contract_review' if warnings else 'mechanical_contract_checks_passed'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',required=True)
    parser.add_argument('--result',required=True)
    parser.add_argument('--output-dir')
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    report=check(args.case,args.result,args.output_dir)
    path=Path(args.out);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'errors':report['errors'],'warnings':report['warnings']},ensure_ascii=False))
    return 1 if report['errors'] else 2 if report['warnings'] else 0


if __name__=='__main__':
    raise SystemExit(main())
