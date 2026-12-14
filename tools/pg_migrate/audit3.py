# -*- coding: utf-8 -*-
import re, glob, os
ROOT = r'D:\ai\dsh\aierp\jshERP'
XML = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml', '*.xml'))
for col in ['enabled', 'is_default', 'state']:
    print('=== XML refs to', col, '===')
    n = 0
    for f in XML:
        s = open(f, encoding='utf-8').read()
        for m in re.finditer(r'\b' + col + r'\b', s):
            ln = s.count('\n', 0, m.start()) + 1
            seg = s[max(0, m.start() - 45):m.start() + 45].replace('\n', ' ')
            print(' ', os.path.basename(f), ln, seg)
            n += 1
    print('  total', n)

print('\n=== entity field types ===')
base = os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'java', 'com', 'jsh', 'erp', 'datasource', 'entities')
for f in ['Account.java', 'Depot.java', 'Function.java', 'Material.java', 'InOutItem.java', 'User.java', 'Tenant.java']:
    p = os.path.join(base, f)
    s = open(p, encoding='utf-8').read()
    print('---', f)
    for m in re.finditer(r'private\s+(\w+)\s+(\w+)\s*;', s):
        typ, name = m.group(1), m.group(2)
        if name.lower() in ('enabled', 'isdefault', 'is_default', 'state', 'status'):
            print('   ', typ, name)
