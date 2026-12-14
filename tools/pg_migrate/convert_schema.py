# -*- coding: utf-8 -*-
"""
Convert jshERP MySQL dump (jsh_erp.sql) to PostgreSQL 17 schema + data.
Read-only on source; writes jsh_erp_pg.sql.
"""
import re, os, sys, hashlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp.sql')
DST = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp_pg.sql')

raw = open(SRC, encoding='utf-8').read()


# ---------------- statement splitter (quote/comment aware) ----------------
def split_statements(sql):
    stmts, buf = [], []
    i, n = 0, len(sql)
    while i < n:
        c = sql[i]
        # comments
        if c == '-' and i + 1 < n and sql[i + 1] == '-':
            j = sql.find('\n', i)
            if j == -1:
                break
            i = j + 1
            continue
        if c == '/' and i + 1 < n and sql[i + 1] == '*':
            j = sql.find('*/', i + 2)
            i = n if j == -1 else j + 2
            continue
        if c in ("'", '"', '`'):
            q = c
            buf.append(c)
            i += 1
            while i < n:
                ch = sql[i]
                buf.append(ch)
                if ch == '\\' and q in ("'", '"'):
                    if i + 1 < n:
                        buf.append(sql[i + 1]); i += 2; continue
                    i += 1; continue
                if ch == q:
                    if q == "'" and i + 1 < n and sql[i + 1] == "'":
                        buf.append("'"); i += 2; continue
                    if q == '"' and i + 1 < n and sql[i + 1] == '"':
                        buf.append('"'); i += 2; continue
                    i += 1; break
                i += 1
            continue
        if c == ';':
            s = ''.join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    s = ''.join(buf).strip()
    if s:
        stmts.append(s)
    return stmts


# ---------------- MySQL string literal decoding ----------------
def decode_mysql_string(lit):
    """lit includes surrounding single quotes."""
    assert lit[0] == "'" and lit[-1] == "'"
    body = lit[1:-1]
    out, i, n = [], 0, len(body)
    while i < n:
        ch = body[i]
        if ch == '\\' and i + 1 < n:
            nxt = body[i + 1]
            mapping = {'0': '', "'": "'", '"': '"', 'b': '\b', 'n': '\n',
                       'r': '\r', 't': '\t', 'Z': '\x1a', '\\': '\\',
                       '%': '\\%', '_': '\\_'}
            out.append(mapping.get(nxt, nxt))
            i += 2
            continue
        if ch == "'" and i + 1 < n and body[i + 1] == "'":
            out.append("'"); i += 2; continue
        out.append(ch)
        i += 1
    return ''.join(out)


def pg_literal(text):
    return "'" + text.replace("'", "''") + "'"


# ---------------- type mapping ----------------
def map_type(t):
    t = t.strip()
    low = t.lower()
    m = re.match(r'^(\w+)\s*(\([^)]*\))?', low)
    base = m.group(1)
    args = m.group(2) or ''
    if base in ('bigint', 'int', 'integer'):
        return 'bigint' if base == 'bigint' else 'integer'
    if base == 'tinyint':
        return 'smallint'
    if base == 'smallint':
        return 'smallint'
    if base == 'mediumint':
        return 'integer'
    if base == 'bit':
        return 'boolean'
    if base in ('decimal', 'numeric'):
        return 'numeric' + args.replace(' ', '') if args else 'numeric'
    if base == 'varchar':
        return 'varchar' + args.replace(' ', '')
    if base == 'char':
        return 'char' + args.replace(' ', '')
    if base in ('text', 'tinytext', 'mediumtext', 'longtext'):
        return 'text'
    if base in ('datetime', 'timestamp'):
        return 'timestamp'
    if base == 'date':
        return 'date'
    if base == 'time':
        return 'time'
    if base in ('double',):
        return 'double precision'
    if base in ('float',):
        return 'real'
    if base in ('blob', 'tinyblob', 'mediumblob', 'longblob', 'binary', 'varbinary'):
        return 'bytea'
    if base == 'json':
        return 'jsonb'
    if base == 'year':
        return 'integer'
    return t


# ---------------- column definition ----------------
def parse_column(item):
    m = re.match(r'`(\w+)`\s+(.*)$', item, re.S)
    if not m:
        return None
    name, rest = m.group(1), m.group(2).strip()

    comment = None
    cm = re.search(r"\bCOMMENT\s+('(?:[^'\\]|\\.|'')*')", rest, re.S)
    if cm:
        comment = decode_mysql_string(cm.group(1))
        rest = (rest[:cm.start()] + rest[cm.end():]).strip()

    # strip charset/collate
    rest = re.sub(r'\bCHARACTER\s+SET\s+\w+', '', rest, flags=re.I)
    rest = re.sub(r'\bCOLLATE\s+\w+', '', rest, flags=re.I)

    auto_inc = bool(re.search(r'\bAUTO_INCREMENT\b', rest, re.I))
    rest = re.sub(r'\bAUTO_INCREMENT\b', '', rest, flags=re.I)

    not_null = bool(re.search(r'\bNOT\s+NULL\b', rest, re.I))
    rest = re.sub(r'\bNOT\s+NULL\b', '', rest, flags=re.I)

    default_sql = None
    dm = re.search(r"\bDEFAULT\s+((?:b'[01]+')|(?:'(?:[^'\\]|\\.|'')*')|(?:-?\d+(?:\.\d+)?)|NULL|CURRENT_TIMESTAMP(?:\(\d*\))?)",
                   rest, re.I)
    if dm:
        dval = dm.group(1)
        rest = (rest[:dm.start()] + rest[dm.end():]).strip()
        low = dval.lower()
        if low == 'null':
            default_sql = None
        elif re.match(r"b'[01]+'", low):
            default_sql = 'TRUE' if '1' in low else 'FALSE'
        elif low.startswith('current_timestamp'):
            default_sql = 'CURRENT_TIMESTAMP'
        else:
            default_sql = dval

    # remaining leading token(s) are the type
    tm = re.match(r'^([A-Za-z]+)(\s*\([^)]*\))?', rest.strip())
    if not tm:
        raise ValueError('cannot parse type: ' + item)
    coltype = map_type(tm.group(0))

    parts = [name, coltype]
    if auto_inc:
        parts.append('GENERATED BY DEFAULT AS IDENTITY')
    else:
        if default_sql is not None:
            parts.append('DEFAULT ' + default_sql)
        if not_null:
            parts.append('NOT NULL')
    return {'name': name, 'def': ' '.join(parts), 'comment': comment,
            'identity': auto_inc, 'null': not not_null}


# ---------------- create table ----------------
def convert_create_table(stmt):
    m = re.match(r"CREATE\s+TABLE\s+`(\w+)`\s*\((.*)\n\)\s*(ENGINE[^;]*)$", stmt, re.S | re.I)
    if not m:
        m = re.match(r"CREATE\s+TABLE\s+`(\w+)`\s*\((.*)\)\s*(ENGINE[^;]*)$", stmt, re.S | re.I)
    if not m:
        raise ValueError('cannot parse CREATE TABLE: ' + stmt[:120])
    table, body, tail = m.group(1), m.group(2), m.group(3)

    # split body into items (comma at depth 0, quote aware)
    items, buf, depth, i, n = [], [], 0, 0, len(body)
    while i < n:
        c = body[i]
        if c in ("'", '"'):
            q = c; buf.append(c); i += 1
            while i < n:
                ch = body[i]; buf.append(ch)
                if ch == '\\' and i + 1 < n:
                    buf.append(body[i + 1]); i += 2; continue
                if ch == q:
                    if i + 1 < n and body[i + 1] == q:
                        buf.append(q); i += 2; continue
                    i += 1; break
                i += 1
            continue
        if c == '`':
            j = body.find('`', i + 1); buf.append(body[i:j + 1]); i = j + 1; continue
        if c == '(':
            depth += 1; buf.append(c); i += 1; continue
        if c == ')':
            depth -= 1; buf.append(c); i += 1; continue
        if c == ',' and depth == 0:
            items.append(''.join(buf).strip()); buf = []; i += 1; continue
        buf.append(c); i += 1
    if ''.join(buf).strip():
        items.append(''.join(buf).strip())

    cols, pk, indexes, comments = [], None, [], []
    for it in items:
        low = it.strip()
        if not low:
            continue
        up = low.upper()
        if up.startswith('PRIMARY KEY'):
            cm = re.search(r'\(([^)]*)\)', low)
            cols_in = [c.strip().strip('`') for c in cm.group(1).split(',')]
            pk = cols_in
        elif up.startswith('UNIQUE INDEX') or up.startswith('UNIQUE KEY'):
            im = re.match(r'UNIQUE\s+(?:INDEX|KEY)\s+`(\w+)`\s*\(([^)]*)\)', low, re.I)
            idx_cols = [c.strip().strip('`') for c in im.group(2).split(',')]
            indexes.append({'name': im.group(1), 'cols': idx_cols, 'unique': True})
        elif up.startswith('INDEX') or up.startswith('KEY'):
            im = re.match(r'(?:INDEX|KEY)\s+`(\w+)`\s*\(([^)]*)\)', low, re.I)
            if im:
                idx_cols = [c.strip().strip('`') for c in im.group(2).split(',')]
                indexes.append({'name': im.group(1), 'cols': idx_cols, 'unique': False})
        elif up.startswith('CONSTRAINT') or up.startswith('FOREIGN KEY') or up.startswith('CHECK'):
            pass
        else:
            col = parse_column(low)
            if col:
                cols.append(col)
                if col['comment']:
                    comments.append((col['name'], col['comment']))

    table_comment = None
    tcm = re.search(r"COMMENT\s*=\s*'((?:[^'\\]|\\.|'')*)'", tail)
    if tcm:
        table_comment = decode_mysql_string("'" + tcm.group(1) + "'")

    out = []
    col_defs = [c['def'] for c in cols]
    if pk:
        col_defs.append('PRIMARY KEY (' + ', '.join(pk) + ')')
    out.append('CREATE TABLE %s (\n    %s\n);' % (table, ',\n    '.join(col_defs)))
    if table_comment:
        out.append("COMMENT ON TABLE %s IS %s;" % (table, pg_literal(table_comment)))
    for cname, ctext in comments:
        out.append("COMMENT ON COLUMN %s.%s IS %s;" % (table, cname, pg_literal(ctext)))
    for idx in indexes:
        prefix = 'ux' if idx['unique'] else 'ix'
        base = '%s_%s_%s' % (prefix, table, idx['name'])
        base = re.sub(r'[^A-Za-z0-9_]', '_', base)
        if len(base) > 63:
            base = base[:47] + '_' + hashlib.md5(base.encode()).hexdigest()[:12]
        kind = 'CREATE UNIQUE INDEX' if idx['unique'] else 'CREATE INDEX'
        out.append('%s %s ON %s (%s);' % (kind, base, table, ', '.join(idx['cols'])))
    return '\n'.join(out), cols, table


# ---------------- insert ----------------
def convert_insert(stmt, cols_by_table):
    m = re.match(r"INSERT\s+INTO\s+`(\w+)`\s+VALUES\s*(.*)$", stmt, re.S | re.I)
    if not m:
        raise ValueError('cannot parse INSERT: ' + stmt[:100])
    table, rest = m.group(1), m.group(2).strip()
    assert rest.startswith('(') and rest.endswith(')')
    body = rest[1:-1]

    tokens, buf, i, n = [], [], 0, len(body)
    while i < n:
        c = body[i]
        if c == "'":
            j = i + 1
            while j < n:
                if body[j] == '\\':
                    j += 2; continue
                if body[j] == "'":
                    if j + 1 < n and body[j + 1] == "'":
                        j += 2; continue
                    break
                j += 1
            buf.append(body[i:j + 1]); i = j + 1; continue
        if c == ',':
            tokens.append(''.join(buf).strip()); buf = []; i += 1; continue
        buf.append(c); i += 1
    if ''.join(buf).strip() or body.strip() == '':
        tokens.append(''.join(buf).strip())

    vals = []
    for t in tokens:
        t = t.strip()
        if t.upper() == 'NULL':
            vals.append('NULL'); continue
        bm = re.match(r"b'([01]+)'", t, re.I)
        if bm:
            vals.append('TRUE' if '1' in bm.group(1) else 'FALSE'); continue
        if t.startswith("'") and t.endswith("'"):
            vals.append(pg_literal(decode_mysql_string(t))); continue
        vals.append(t)

    colnames = [c['name'] for c in cols_by_table[table]]
    if len(colnames) != len(vals):
        raise ValueError('column/value mismatch %s: %d vs %d' % (table, len(colnames), len(vals)))
    return 'INSERT INTO %s (%s) VALUES (%s);' % (
        table, ', '.join(colnames), ', '.join(vals))


def main():
    stmts = split_statements(raw)
    out = []
    out.append('-- jshERP PostgreSQL 17 schema + seed data (auto-converted from MySQL dump)')
    out.append('-- Source: jshERP-boot/docs/jsh_erp.sql')
    out.append("SET client_encoding TO 'UTF8';")
    out.append("SET standard_conforming_strings = on;")
    out.append('')
    cols_by_table = {}
    tables = []
    inserts = []
    for s in stmts:
        low = s.lstrip().lower()
        if low.startswith('set '):
            continue
        if low.startswith('drop table'):
            dm = re.match(r'DROP\s+TABLE\s+IF\s+EXISTS\s+`(\w+)`', s, re.I)
            if dm:
                out.append('DROP TABLE IF EXISTS %s CASCADE;' % dm.group(1))
            continue
        if low.startswith('create table'):
            block, cols, table = convert_create_table(s)
            cols_by_table[table] = cols
            tables.append(table)
            out.append('')
            out.append(block)
            continue
        if low.startswith('insert into'):
            inserts.append(s)
            continue
        # ignore LOCK/UNLOCK/etc
    # data
    out.append('')
    out.append('-- ---- seed data ----')
    for s in inserts:
        out.append(convert_insert(s, cols_by_table))
    # reset identity sequences
    out.append('')
    out.append('-- ---- reset identity sequences ----')
    for t in tables:
        for c in cols_by_table[t]:
            if c['identity']:
                cn = c['name']
                out.append(
                    "SELECT setval(pg_get_serial_sequence('%s','%s'), "
                    "COALESCE((SELECT MAX(%s) FROM %s), 1), "
                    "(SELECT COUNT(*)>0 FROM %s));" % (t, cn, cn, t, t))
    with open(DST, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('tables=%d inserts=%d -> %s' % (len(tables), len(inserts), DST))


if __name__ == '__main__':
    main()
