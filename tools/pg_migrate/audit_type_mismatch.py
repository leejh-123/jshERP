# -*- coding: utf-8 -*-
"""Static type-mismatch audit: string column compared with numeric column/literal (MySQL implicit cast pitfalls)."""
import re, os, glob
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SQLF = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
XML_DIR = os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml')

text = open(SQLF, encoding='utf-8').read()
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)
schema = {}
for m in tbl_re.finditer(text):
    t = m.group(1)
    cols = {}
    for line in m.group(2).split('\n'):
        cm = re.match(r'\s*`(\w+)`\s+(\w+)', line)
        if cm:
            c, typ = cm.group(1), cm.group(2).lower()
            if typ in ('varchar', 'char', 'text', 'longtext', 'mediumtext', 'tinytext'):
                cols[c] = 'str'
            elif typ in ('bigint', 'int', 'integer', 'tinyint', 'smallint', 'decimal', 'float', 'double'):
                cols[c] = 'num'
            elif typ == 'bit':
                cols[c] = 'bool'
            elif typ in ('datetime', 'timestamp', 'date'):
                cols[c] = 'date'
    schema[t] = cols

# unify column class if same name has conflicting classes
col_classes = {}
for t, cols in schema.items():
    for c, k in cols.items():
        col_classes.setdefault(c.lower(), set()).add(k)

KEYWORDS = set('where left right inner outer join on and or group order limit union all as set from select having by asc desc'.split())
rx_alias = re.compile(r'\b(?:from|join)\s+(jsh_\w+)\s+(?:as\s+)?([A-Za-z_]\w*)', re.I)
rx_comma = re.compile(r',\s*(jsh_\w+)\s+(?:as\s+)?([A-Za-z_]\w*)', re.I)
rx_cmp = re.compile(
    r'(?P<a>(?:\b\w+\.)?\w+)\s*(?P<op>=|!=|<>|>=|<=|>|<)\s*'
    r"(?P<b>(?:\b\w+\.)?\w+|'[^']*'|-?\d+(?:\.\d+)?|TRUE|FALSE)", re.I)

findings = []

def classify_token(tok, amap, bare_allowed=True):
    tok = tok.strip()
    if tok.upper() in ('TRUE', 'FALSE'):
        return ('lit', 'bool')
    if re.fullmatch(r'-?\d+(\.\d+)?', tok):
        return ('lit', 'num')
    if tok.startswith("'"):
        return ('lit', 'str')
    if '.' in tok:
        al, cl = tok.split('.', 1)
        tb = amap.get(al.lower())
        if tb and cl.lower() in schema[tb]:
            return ('col', schema[tb][cl.lower()])
        s = col_classes.get(cl.lower())
        if s and len(s) == 1:
            return ('col', next(iter(s)))
        return None
    # bare
    s = col_classes.get(tok.lower())
    if s and len(s) == 1:
        return ('col', next(iter(s)))
    return None

for f in sorted(glob.glob(os.path.join(XML_DIR, '*.xml'))):
    tree = ET.parse(f)
    for el in tree.iter():
        tag = el.tag if isinstance(el.tag, str) else ''
        if tag.lower() not in ('select', 'update', 'delete', 'insert'):
            continue
        body = ''.join(el.itertext())
        amap = {}
        for rx in (rx_alias, rx_comma):
            for m in rx.finditer(body):
                tb, al = m.group(1), m.group(2)
                if al.lower() in KEYWORDS:
                    continue
                if tb in schema:
                    amap.setdefault(al.lower(), tb)
        # implicit table name alias
        for tb in schema:
            if re.search(r'\b(from|join|,)\s+' + tb + r'\b', body, re.I):
                amap.setdefault(tb.lower(), tb)
        for m in rx_cmp.finditer(body):
            a, b, op = m.group('a'), m.group('b'), m.group('op')
            if '#{' in a or '${' in a or '#{' in b or '${' in b:
                continue
            ca = classify_token(a, amap)
            cb = classify_token(b, amap)
            if not ca or not cb:
                continue
            ka, va = ca
            kb, vb = cb
            bad = False
            # column vs column: str <-> num is a real error in PG
            if ka == 'col' and kb == 'col' and {va, vb} == {'str', 'num'}:
                bad = True
            # string column vs numeric literal (unquoted) is a real error
            if ka == 'col' and va == 'str' and kb == 'lit' and vb == 'num':
                bad = True
            if kb == 'col' and vb == 'str' and ka == 'lit' and va == 'num':
                bad = True
            if bad:
                ln = body.count('\n', 0, m.start()) + 1
                findings.append((os.path.basename(f), el.get('id', '?'), ln,
                                 m.group(0).strip(), ca, cb))

print('type-mismatch findings:', len(findings))
seen = set()
for x in findings:
    k = (x[0], x[1], x[3])
    if k in seen:
        continue
    seen.add(k)
    print('  %s #%s : %s   [%s vs %s]' % (x[0], x[1], x[3], x[4], x[5]))
