# -*- coding: utf-8 -*-
import re, os, glob, collections
ROOT = r'D:\ai\dsh\aierp\jshERP'
SQL = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
text = open(SQL, encoding='utf-8').read()
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)

bitcols, tinycols = [], []
for m in tbl_re.finditer(text):
    name, body = m.group(1), m.group(2)
    for line in body.split('\n'):
        line = line.strip().rstrip(',')
        cm = re.match(r'`(\w+)`\s+(\w+)', line)
        if cm:
            c, typ = cm.group(1), cm.group(2).lower()
            if typ == 'bit':
                bitcols.append((name, c))
            if typ == 'tinyint':
                tinycols.append((name, c, line))
print('BIT columns:')
for t, c in bitcols: print('  ', t, c)
print('TINYINT columns:')
for t, c, l in tinycols: print('  ', t, c, '|', l)

# comparisons on bit col names anywhere in XML
XML = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml', '*.xml'))
names = sorted({c for _, c in bitcols})
print('\ncomparisons on bit columns in XML:')
rx = re.compile(r'\b(' + '|'.join(re.escape(n) for n in names) + r')\s*(=|!=|<>)\s*(b?\'?[01]\'?|true|false|TRUE|FALSE)\b', re.I)
for f in XML:
    s = open(f, encoding='utf-8').read()
    for mm in rx.finditer(s):
        ln = s.count('\n', 0, mm.start()) + 1
        print('  ', os.path.basename(f), ln, mm.group(0), '||', s[max(0,mm.start()-35):mm.start()+35].replace('\n',' '))

# also 'state=1' etc with no space already covered. count distinct literals
print('\nSummary literal counts:')
cnt = collections.Counter()
for f in XML:
    s = open(f, encoding='utf-8').read()
    for mm in rx.finditer(s):
        cnt[mm.group(3).lower()] += 1
print(dict(cnt))
