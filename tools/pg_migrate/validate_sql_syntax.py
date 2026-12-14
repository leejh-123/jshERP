# -*- coding: utf-8 -*-
"""Static checks on mapper XML after conversion using lxml text extraction + pglast parse."""
import re, os, glob
from pglast import parse_sql
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
XML_DIR = os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml')

files = sorted(glob.glob(os.path.join(XML_DIR, '*.xml')))
parser = ET.XMLParser()
total = parsed = failed = skipped = 0
fails = []
parse_errors = []

def clean(body):
    body = re.sub(r'--[^\n]*', ' ', body)
    body = re.sub(r'#\{[^}]*\}', 'NULL', body)
    def dollar(m):
        inner = m.group(1)
        if 'order' in inner.lower():
            return 'asc'
        return 'id'
    body = re.sub(r'\$\{([^}]*)\}', dollar, body)
    body = body.replace('&gt;', '>').replace('&lt;', '<').replace('&amp;', '&')
    body = re.sub(r'\bin\s+NULL\b', 'in (NULL)', body, flags=re.I)
    body = re.sub(r'\bin\s*\(\s*NULL\s*\)', 'in (NULL)', body, flags=re.I)
    body = re.sub(r'\s+', ' ', body).strip().rstrip(';').strip()
    body = re.sub(r'^(and|or)\b', '', body, flags=re.I).strip()
    body = re.sub(r'\b(and|or)$', '', body, flags=re.I).strip()
    body = re.sub(r'\band\s+and\b', 'and', body, flags=re.I)
    body = re.sub(r'\bwhere\s*$', '', body, flags=re.I).strip()
    return body

for f in files:
    try:
        tree = ET.parse(f)
    except Exception as e:
        parse_errors.append((os.path.basename(f), str(e)[:160]))
        continue
    for el in tree.iter():
        tag = el.tag if isinstance(el.tag, str) else ''
        if tag.lower() not in ('select', 'insert', 'update', 'delete'):
            continue
        sid = el.get('id', '?')
        body = ''.join(el.itertext())
        if '<include' in body or el.find('include') is not None:
            skipped += 1
            continue
        total += 1
        c = clean(body)
        try:
            parse_sql(c)
            parsed += 1
        except Exception as e:
            failed += 1
            if tag.lower() == 'select':
                fails.append((os.path.basename(f), sid, tag, str(e).split('\n')[0][:140], c[:260]))

print('files=%d  xml_parse_errors=%d' % (len(files), len(parse_errors)))
for x in parse_errors:
    print('  XML ERR', x)
print('statements=%d parsed=%d failed=%d skipped(includes)=%d' % (total, parsed, failed, skipped))
print('--- failures ---')
for x in fails:
    print('\n[%s #%s %s] %s' % (x[0], x[1], x[2], x[3]))
    print('   ', x[4])
print('\nfailures total:', len(fails))
