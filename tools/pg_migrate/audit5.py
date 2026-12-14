# -*- coding: utf-8 -*-
import re, os, collections
ROOT = r'D:\ai\dsh\aierp\jshERP'
SQL = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
lines = open(SQL, encoding='utf-8').read().split('\n')

print('total lines', len(lines))
startswith = collections.Counter()
for l in lines:
    t = l.strip()
    if not t: continue
    key = t.split()[0].upper()
    startswith[key] += 1
print('line starters:', dict(startswith))

# INSERT spanning multiple lines? lines starting with INSERT vs total 'INSERT INTO'
raw = open(SQL, encoding='utf-8').read()
print('INSERT INTO occurrences:', raw.count('INSERT INTO'))
print('insert line count:', sum(1 for l in lines if l.strip().upper().startswith('INSERT')))

# index line forms
print('\nindex line forms:')
forms = collections.Counter()
for l in lines:
    t = l.strip().rstrip(',')
    if re.match(r'(PRIMARY KEY|UNIQUE INDEX|INDEX|UNIQUE KEY|KEY)\b', t, re.I):
        fmt = re.sub(r'`\w+`', '`X`', t)
        fmt = re.sub(r'\(\s*`X`(\s*,\s*`X`)*\s*\)', '(`X`,...)', fmt)
        fmt = re.sub(r'\d+', 'N', fmt)
        forms[fmt] += 1
for k, v in forms.items(): print('  ', v, k)

print('\nDEFAULT b\' literals:')
for m in re.finditer(r"DEFAULT\s+b'[01]+'", raw): print('  ', m.group(0))

print('\nAUTO_INCREMENT = table options:', len(re.findall(r'AUTO_INCREMENT\s*=\s*\d+', raw)))
print('backslash occurrences in file:', raw.count('\\'))
# sample backslash contexts
for m in list(re.finditer(r'\\', raw))[:20]:
    print('   ctx:', repr(raw[max(0,m.start()-20):m.start()+20]))

print('\nmulti-line INSERT check:')
# find INSERT statements that do not end with ); on same line
for i, l in enumerate(lines):
    t = l.strip()
    if t.upper().startswith('INSERT') and not t.rstrip().endswith(';'):
        print('   multiline at line', i+1, repr(t[:80]))
print('done')
