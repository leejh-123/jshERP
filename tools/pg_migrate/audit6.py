# -*- coding: utf-8 -*-
import re, os, glob, collections
ROOT = r'D:\ai\dsh\aierp\jshERP'
SQL = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
text = open(SQL, encoding='utf-8').read()
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)
strcols = set()
numcols = set()
for m in tbl_re.finditer(text):
    for line in m.group(2).split('\n'):
        cm = re.match(r'\s*`(\w+)`\s+(\w+)', line)
        if cm:
            c, typ = cm.group(1), cm.group(2).lower()
            if typ in ('varchar', 'char', 'text', 'longtext', 'mediumtext'):
                strcols.add(c.lower())
            elif typ in ('bigint', 'int', 'tinyint', 'smallint', 'decimal', 'bit'):
                numcols.add(c.lower())
only_str = strcols - numcols
print('string-only columns:', len(only_str))

XML = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml', '*.xml'))
rx = re.compile(r'(?<![\w.])(\w+(?:\.\w+)?)\s*(=|!=|<>|>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)(?![\w.])')
rx_in = re.compile(r'(?<![\w.])(\w+(?:\.\w+)?)\s+(?:not\s+)?in\s*\(([^)]*)\)', re.I)
hits = collections.Counter()
details = []
for f in XML:
    s = open(f, encoding='utf-8').read()
    for mm in rx.finditer(s):
        col = mm.group(1).split('.')[-1].lower()
        if col in only_str:
            ln = s.count('\n', 0, mm.start()) + 1
            details.append((os.path.basename(f), ln, mm.group(0).strip(), s[max(0,mm.start()-30):mm.start()+40].replace('\n',' ')))
            hits[col] += 1
print('numeric comparison on string column, total:', sum(hits.values()))
for d in details:
    print('  ', d[0], d[1], d[2], '||', d[3])
print('by column:', dict(hits))
