# -*- coding: utf-8 -*-
"""Audit MySQL-specific artifacts in jshERP before PG17 migration."""
import re, os, glob, collections

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SQL = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')

text = open(SQL, encoding='utf-8').read()

# ---- create tables ----
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)
tables = {}
for m in tbl_re.finditer(text):
    name, body = m.group(1), m.group(2)
    cols = []
    for line in body.split('\n'):
        line = line.strip().rstrip(',')
        cm = re.match(r'`(\w+)`\s+([^\s]+)', line)
        if cm and not line.upper().startswith(('PRIMARY', 'INDEX', 'UNIQUE', 'KEY', 'CONSTRAINT')):
            cols.append((cm.group(1), cm.group(2), line))
    tables[name] = cols
print('tables:', len(tables))

types = collections.Counter()
for t, cols in tables.items():
    for c, typ, _ in cols:
        types[re.sub(r'\(.*', '', typ.lower())] += 1
print('column types:', dict(types))

# reserved words used as column names
PG_RESERVED = set('''all analyse analyze and any array as asc asymmetric both case cast check collate column
constraint create current_catalog current_date current_role current_time current_timestamp current_user default
deferrable desc distinct do else end except false fetch for foreign from grant group having in initially
intersect into lateral leading limit localtime localtimestamp not null offset on only or order placing primary
references returning select session_user some symmetric table then to trailing true union unique user using
variadic when where window with authorization binary collation concurrently cross current_schema freeze full
ilike inner is isnull join left like natural notnull outer overlaps right similar tablesample verbose'''.split())
hits = collections.defaultdict(list)
for t, cols in tables.items():
    for c, typ, _ in cols:
        if c.lower() in PG_RESERVED:
            hits[c.lower()].append(t)
print('reserved-word columns:', dict(hits))

# ---- mapper XML syntax inventory ----
XML = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml', '*.xml'))
patterns = {
    'IFNULL': r'IFNULL\s*\(',
    'DATE_FORMAT': r'DATE_FORMAT\s*\(',
    'GROUP_CONCAT': r'GROUP_CONCAT\s*\(',
    'FIND_IN_SET': r'FIND_IN_SET\s*\(',
    'LIMIT x,y': r'LIMIT\s+[\d#${}]+\s*,',
    'LIMIT n': r'\bLIMIT\s+',
    'backtick': r'`',
    'IF(': r'\bIF\s*\(',
    'DATE(': r'\bDATE\s*\(',
    'NOW()': r'\bNOW\s*\(\s*\)',
    'CURDATE': r'CURDATE',
    'UNIX_TIMESTAMP': r'UNIX_TIMESTAMP',
    'SUBSTRING_INDEX': r'SUBSTRING_INDEX',
    'CONVERT': r'\bCONVERT\s*\(',
    'STR_TO_DATE': r'STR_TO_DATE',
    'ON DUPLICATE': r'ON\s+DUPLICATE\s+KEY',
    'REPLACE INTO': r'REPLACE\s+INTO',
    'INSERT IGNORE': r'INSERT\s+IGNORE',
    '= TRUE/FALSE': r'=\s*(?:TRUE|FALSE)\b',
    'LIKE binary': r'LIKE\s+BINARY',
    'x  !=  ': r'!=',
}
for label, pat in patterns.items():
    files = []
    total = 0
    rx = re.compile(pat, re.I)
    for f in XML:
        s = open(f, encoding='utf-8').read()
        n = len(rx.findall(s))
        if n:
            files.append((os.path.basename(f), n))
            total += n
    print(f'{label:14} total={total:4} files={len(files)}')

# group_concat / find_in_set / date_format locations
for label, pat in [('DATE_FORMAT', r'DATE_FORMAT\s*\('), ('GROUP_CONCAT', r'GROUP_CONCAT\s*\('), ('FIND_IN_SET', r'FIND_IN_SET\s*\(')]:
    rx = re.compile(pat, re.I)
    print(f'--- {label} ---')
    for f in XML:
        s = open(f, encoding='utf-8').read()
        for mm in rx.finditer(s):
            line = s.count('\n', 0, mm.start()) + 1
            print(' ', os.path.basename(f), line, s[mm.start():mm.start()+70].replace('\n', ' '))

# ---- Java SQL strings ----
JAVA = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'java', '**', '*.java'), recursive=True)
jrx = re.compile(r'IFNULL|DATE_FORMAT|GROUP_CONCAT|FIND_IN_SET|\bLIMIT\b|ON DUPLICATE', re.I)
print('--- Java SQL hits ---')
for f in JAVA:
    s = open(f, encoding='utf-8').read()
    for mm in jrx.finditer(s):
        line = s.count('\n', 0, mm.start()) + 1
        print(' ', os.path.relpath(f, ROOT), line, s[max(0, mm.start()-40):mm.start()+60].replace('\n', ' '))
