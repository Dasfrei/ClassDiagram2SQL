#!/usr/bin/env python3
"""
Regenerates the results of every example in examples/ and compares them with the
saved files.

It uses the Flask test client on app.py, i.e. exactly the same code path as the
POST /convert endpoint. It does not modify the application code.

Usage (from the repository root):
    python scripts/run_examples.py            # compare and show differences
    python scripts/run_examples.py --write    # write the results into the examples

Exit code 1 if there are differences (compare mode).
Examples live in examples/<category>/<example>/ and each has one model file:
.xml (SAP Signavio) or .xmi (BOUML).
The SQL (MySQL/MariaDB) goes to output.sql and the audit report to audit_report.txt.
If the model is rejected, the error message goes to error.txt.
Example "minimal_1N" also gets output_ansi.sql (ANSI dialect).
The "Generated On" line (date and time) is ignored when comparing.
"""
import difflib
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from app import app  # noqa: E402  (imports the application without changing it)

EXAMPLES_DIR = os.path.join(ROOT, 'examples')
ANSI_TOO = {'minimal_1N'}
TS = re.compile(r'^(--\s*Generated On\s*:).*$|^(Generated On\s*:).*$', re.M)


def normalise(text):
    return TS.sub(lambda m: (m.group(1) or m.group(2)) + ' <ignored>', text)


def convert(client, model_path, dialect):
    tool = 'bouml' if model_path.lower().endswith('.xmi') else 'signavio'
    with open(model_path, 'rb') as fh:
        resp = client.post('/convert', data={
            'file': (io.BytesIO(fh.read()), os.path.basename(model_path)),
            'tool': tool,
            'dialect': dialect,
        }, content_type='multipart/form-data')
    return resp.status_code, resp.get_json()


def expected_files(folder, model_path):
    """Returns {file name: content} for one example."""
    client = app.test_client()
    out = {}
    status, data = convert(client, model_path, 'mysql')
    if status == 200:
        out['output.sql'] = data['sql']
        out['audit_report.txt'] = data['audit']
        if os.path.basename(folder) in ANSI_TOO:
            _, ansi = convert(client, model_path, 'ansi')
            out['output_ansi.sql'] = ansi['sql']
    else:
        out['error.txt'] = data.get('error', '') + '\n'
    return out


def main():
    write = '--write' in sys.argv
    differences = 0
    folders = []
    for dirpath, dirnames, filenames in os.walk(EXAMPLES_DIR):
        dirnames.sort()
        if any(f.lower().endswith(('.xml', '.xmi')) for f in filenames):
            folders.append(dirpath)
    for folder in sorted(folders):
        name = os.path.relpath(folder, EXAMPLES_DIR).replace(os.sep, '/')
        models = [f for f in os.listdir(folder) if f.lower().endswith(('.xml', '.xmi'))]
        expected = expected_files(folder, os.path.join(folder, models[0]))
        for fname, content in expected.items():
            path = os.path.join(folder, fname)
            if write:
                with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                    fh.write(content)
                print(f'written    {name}/{fname}')
                continue
            if not os.path.exists(path):
                print(f'MISSING    {name}/{fname}')
                differences += 1
                continue
            with open(path, encoding='utf-8', newline='') as fh:
                saved = fh.read()
            if normalise(saved).replace('\r\n', '\n') == normalise(content):
                print(f'same       {name}/{fname}')
            else:
                differences += 1
                print(f'DIFFERENT  {name}/{fname}')
                diff = difflib.unified_diff(
                    normalise(saved).replace('\r\n', '\n').splitlines(),
                    normalise(content).splitlines(),
                    'saved', 'generated now', lineterm='', n=1)
                for line in list(diff)[:30]:
                    print('    ' + line)
    if not write:
        print('\nNo differences.' if not differences else f'\n{differences} file(s) differ.')
        sys.exit(1 if differences else 0)


if __name__ == '__main__':
    main()
