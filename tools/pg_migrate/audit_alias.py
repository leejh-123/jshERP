# -*- coding: utf-8 -*-
import re, glob, os
RES = set('''all analyse analyze and any array as asc asymmetric both case cast check collate column constraint create
current_catalog current_date current_role current_time current_timestamp current_user default deferrable desc distinct do
else end except false fetch for foreign from grant group having in initially intersect into lateral leading limit
localtime localtimestamp not null offset on only or order placing primary references returning select session_user
some symmetric table then to trailing true union unique user using variadic when where window with authorization
binary collation concurrently cross current_schema freeze full ilike inner is isnull join left like natural notnull
outer overlaps right similar tablesample verbose'''.split())
rx = re.compile(r'(?:from|join)\s+[`\w.\"]+\s+(?:as\s+)?([A-Za-z_]\w*)', re.I)
hits = {}
for f in glob.glob(r'jshERP-boot/src/main/resources/mapper_xml/*.xml'):
    s = open(f, encoding='utf-8').read()
    for m in rx.finditer(s):
        a = m.group(1).lower()
        if a in RES:
            ln = s.count('\n', 0, m.start()) + 1
            hits.setdefault(a, []).append((os.path.basename(f), ln))
for k, v in hits.items():
    print(k, v[:12])
print('total reserved aliases:', sum(len(v) for v in hits.values()))
