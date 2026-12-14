# -*- coding: utf-8 -*-
import re, os, glob, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SQL = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
text = open(SQL, encoding='utf-8').read()

# per-table columns with full line
tbl_re = re.compile(r'CREATE TABLE `(\w+)`\s*\((.*?)\n\)\s*ENGINE', re.S)
for m in tbl_re.finditer(text):
    name, body = m.group(1), m.group(2)
    print('###', name)
    for line in body.split('\n'):
        print('   ', line.strip().rstrip(','))

print('\n==== special DDL tokens ====')
for tok in ['ON UPDATE', 'AUTO_INCREMENT', 'UNIQUE KEY', 'KEY `', 'DEFAULT ', 'USING BTREE', 'CHARACTER SET', 'COLLATE']:
    print(f'{tok!r}: {len(re.findall(re.escape(tok), text))}')

XML = glob.glob(os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml', '*.xml'))
more = {
 '||': r'\|\|', '&&': r'&&', 'TIMESTAMPDIFF': r'TIMESTAMPDIFF', 'DATEDIFF': r'DATEDIFF',
 'DATE_ADD/SUB': r'DATE_(ADD|SUB)', 'ADDDATE': r'ADDDATE', 'LENGTH(': r'\bLENGTH\s*\(',
 'CHAR_LENGTH': r'CHAR_LENGTH', 'LOCATE': r'\bLOCATE\s*\(', 'INSTR': r'\bINSTR\s*\(',
 'LEFT(': r'\bLEFT\s*\(', 'RIGHT(': r'\bRIGHT\s*\(', 'SUBSTR': r'SUBSTR', 'RAND()': r'RAND\s*\(',
 'CEIL/FLOOR': r'\b(CEIL|FLOOR)\w*\s*\(', 'TRUNCATE(': r'\bTRUNCATE\s*\(', 'FORMAT(': r'\bFORMAT\s*\(',
 "b'1'": r"b'1'", "= '1'": r"=\s*'1'", 'ROLLUP': r'WITH\s+ROLLUP', 'STRAIGHT_JOIN': r'STRAIGHT_JOIN',
 'SQL_CALC': r'SQL_CALC_FOUND_ROWS', 'REGEXP': r'REGEXP', 'BINARY': r'\bBINARY\b',
 'GROUP BY': r'GROUP\s+BY', 'HAVING': r'\bHAVING\b', 'FOR UPDATE': r'FOR\s+UPDATE',
 'date( col )': r'\bdate\s*\(\s*[a-z_.]+', 'now/curdate': r'\b(NOW|CURDATE|CURRENT_DATE)\b',
}
for label, pat in more.items():
    rx = re.compile(pat, re.I); tot=0; fl=[]
    for f in XML:
        n=len(rx.findall(open(f,encoding='utf-8').read()))
        if n: fl.append((os.path.basename(f),n)); tot+=n
    print(f'{label:14} total={tot:4} files={len(fl)}')

# show || and && occurrences
for label,pat in [('||', r'\|\|'), ('&&', r'&&')]:
    print('---', label, '---')
    for f in XML:
        s=open(f,encoding='utf-8').read()
        for mm in re.finditer(pat,s):
            ln=s.count('\n',0,mm.start())+1
            print('  ',os.path.basename(f),ln,s[max(0,mm.start()-50):mm.start()+50].replace('\n',' '))
