# -*- coding: utf-8 -*-
import re, glob, os
SQL = r'jshERP-boot/docs/jsh_erp.sql'
text = open(SQL, encoding='utf-8').read()
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)
num, st = set(), set()
for m in tbl_re.finditer(text):
    for line in m.group(2).split('\n'):
        cm = re.match(r'\s*`(\w+)`\s+(\w+)', line)
        if cm:
            c, t = cm.group(1).lower(), cm.group(2).lower()
            if t in ('bigint', 'int', 'integer', 'tinyint', 'smallint', 'decimal'):
                num.add(c)
            if t in ('varchar', 'char', 'text', 'longtext', 'mediumtext'):
                st.add(c)
onlynum = num - st
print('numeric-only cols:', len(onlynum))
rx = re.compile(r'(?<![\w.])(\w+(?:\.\w+)?)\s*(=|!=|<>|>=|<=|>|<)\s*#\{([^}]+)\}')
hits = []
for f in glob.glob(r'jshERP-boot/src/main/resources/mapper_xml/*.xml'):
    s = open(f, encoding='utf-8').read()
    for m in rx.finditer(s):
        c = m.group(1).split('.')[-1].lower()
        if c in onlynum:
            ln = s.count('\n', 0, m.start()) + 1
            hits.append((os.path.basename(f), ln, m.group(0).strip()))
print('numeric col vs placeholder:', len(hits))
for h in hits:
    print('  %s:%d  %s' % h)
