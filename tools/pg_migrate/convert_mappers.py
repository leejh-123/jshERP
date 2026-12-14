# -*- coding: utf-8 -*-
"""Rewrite MySQL-specific SQL inside MyBatis mapper XML files to PostgreSQL 17."""
import re, os, glob, shutil, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
XML_DIR = os.path.join(ROOT, 'jshERP-boot', 'src', 'main', 'resources', 'mapper_xml')
BACKUP = os.path.join(ROOT, 'tools', 'pg_migrate', 'backup_mapper_xml')

DATE_FMT = [
    ('%Y', 'YYYY'), ('%y', 'YY'), ('%m', 'MM'), ('%d', 'DD'),
    ('%H', 'HH24'), ('%h', 'HH12'), ('%i', 'MI'), ('%S', 'SS'), ('%s', 'SS'),
    ('%f', 'US'), ('%T', 'HH24:MI:SS'), ('%M', 'Month'), ('%b', 'Mon'),
    ('%j', 'DDD'), ('%W', 'Day'), ('%a', 'Dy'), ('%p', 'AM'),
    ('%r', 'HH12:MI:SS AM'), ('%e', 'FMDD'), ('%c', 'MM'), ('%k', 'HH24'),
    ('%l', 'HH12'),
]

def conv_date_fmt(fmt):
    out = fmt
    for a, b in DATE_FMT:
        out = out.replace(a, b)
    return out

def find_matching(s, open_idx, open_ch='(', close_ch=')'):
    depth = 0
    i = open_idx
    n = len(s)
    quote = None
    while i < n:
        c = s[i]
        if quote:
            if c == '\\':
                i += 2; continue
            if c == quote:
                if i + 1 < n and s[i + 1] == quote:
                    i += 2; continue
                quote = None
            i += 1; continue
        if c in ("'", '"'):
            quote = c; i += 1; continue
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1

def split_top_level(s, sep=','):
    parts, buf, depth, quote, i, n = [], [], 0, None, 0, len(s)
    while i < n:
        c = s[i]
        if quote:
            buf.append(c)
            if c == '\\' and i + 1 < n:
                buf.append(s[i + 1]); i += 2; continue
            if c == quote:
                if i + 1 < n and s[i + 1] == quote:
                    buf.append(s[i + 1]); i += 2; continue
                quote = None
            i += 1; continue
        if c in ("'", '"'):
            quote = c; buf.append(c); i += 1; continue
        if c == '(':
            depth += 1; buf.append(c); i += 1; continue
        if c == ')':
            depth -= 1; buf.append(c); i += 1; continue
        if c == sep and depth == 0:
            parts.append(''.join(buf)); buf = []; i += 1; continue
        buf.append(c); i += 1
    parts.append(''.join(buf))
    return parts

counts = {}

def inc(k, n=1):
    counts[k] = counts.get(k, 0) + n

def tx_date_format(s):
    rx = re.compile(r'date_format\s*\(', re.I)
    out = []
    pos = 0
    while True:
        m = rx.search(s, pos)
        if not m:
            out.append(s[pos:]); break
        out.append(s[pos:m.start()])
        op = s.index('(', m.start())
        cp = find_matching(s, op)
        inner = s[op + 1:cp]
        args = split_top_level(inner)
        if len(args) != 2:
            out.append(s[m.start():cp + 1]); pos = cp + 1; continue
        expr, fmt = args[0].strip(), args[1].strip()
        if len(fmt) >= 2 and fmt[0] in "'\"" and fmt[-1] == fmt[0]:
            f = fmt[1:-1]
            newfmt = conv_date_fmt(f)
            if expr.startswith('#{'):
                expr = 'cast(%s as timestamp)' % expr
            out.append('to_char(%s, %s)' % (expr, "'" + newfmt + "'"))
            inc('date_format')
        else:
            out.append(s[m.start():cp + 1])
        pos = cp + 1
    return ''.join(out)

def tx_group_concat(s):
    rx = re.compile(r'group_concat\s*\(', re.I)
    out = []
    pos = 0
    while True:
        m = rx.search(s, pos)
        if not m:
            out.append(s[pos:]); break
        out.append(s[pos:m.start()])
        op = s.index('(', m.start())
        cp = find_matching(s, op)
        inner = s[op + 1:cp]
        # optional SEPARATOR at top level
        parts = split_top_level(inner)
        sep = "','"
        expr_parts = []
        for p in parts:
            sm = re.match(r'\s*separator\s+(.+)$', p, re.I)
            if sm:
                sep = sm.group(1).strip()
            else:
                expr_parts.append(p)
        expr = ','.join(expr_parts).strip()
        out.append("string_agg(%s, %s)" % (expr, sep))
        inc('group_concat')
        pos = cp + 1
    return ''.join(out)

def tx_find_in_set(s):
    rx = re.compile(r'find_in_set\s*\(', re.I)
    out = []
    pos = 0
    while True:
        m = rx.search(s, pos)
        if not m:
            out.append(s[pos:]); break
        out.append(s[pos:m.start()])
        op = s.index('(', m.start())
        cp = find_matching(s, op)
        args = split_top_level(s[op + 1:cp])
        if len(args) == 2:
            a, b = args[0].strip(), args[1].strip()
            out.append("position(','||%s||',' in ','||%s||',')" % (a, b))
            inc('find_in_set')
        else:
            out.append(s[m.start():cp + 1])
        pos = cp + 1
    return ''.join(out)

def tx_limit(s):
    # limit a,b  ->  limit b offset a   (a,b may be numbers or #{...})
    def repl(m):
        a, b = m.group(1).strip(), m.group(2).strip()
        inc('limit_comma')
        if a in ('0',):
            return 'limit %s' % b
        return 'limit %s offset %s' % (b, a)
    s2 = re.sub(r'\blimit\s+(\d+|#\{[^}]+\})\s*,\s*(\d+|#\{[^}]+\})', repl, s, flags=re.I)
    return s2

def tx_bit(s):
    def repl(m):
        col, op, val = m.group(1), m.group(2), m.group(3)
        truth = 'TRUE' if val.strip("'") == '1' else 'FALSE'
        inc('bit_cmp')
        return '%s %s %s' % (col, op, truth)
    return re.sub(
        r'((?:\w+\.)?(?:enabled|is_default|state))\s*(=|!=|<>)\s*(\'1\'|\'0\'|1|0)(?![\w.])',
        repl, s, flags=re.I)

def tx_strnum(s):
    cols = r'(?:default_flag|enable_batch_number|enable_serial_number|delete_flag|delete_Flag|is_sell)'
    def repl(m):
        inc('strnum_cmp')
        return "%s %s '%s'" % (m.group(1), m.group(2), m.group(3))
    return re.sub(
        r'((?:\w+\.)?' + cols + r')\s*(=|!=|<>)\s*(-?\d+)(?![\w.])',
        repl, s, flags=re.I)

def tx_ifnull(s):
    n = len(re.findall(r'\bifnull\s*\(', s, re.I))
    inc('ifnull', n)
    return re.sub(r'\bifnull\s*\(', 'coalesce(', s, flags=re.I)

def tx_like(s):
    n = len(re.findall(r'(?<![\w])like(?![\w])', s, re.I))
    inc('like', n)
    return re.sub(r'(?<![\w])like(?![\w])', 'ILIKE', s, flags=re.I)

def process(text):
    text = tx_date_format(text)
    text = tx_group_concat(text)
    text = tx_find_in_set(text)
    text = tx_limit(text)
    text = tx_bit(text)
    text = tx_strnum(text)
    text = tx_ifnull(text)
    text = tx_like(text)
    return text

def main():
    if not os.path.isdir(BACKUP):
        os.makedirs(BACKUP)
    files = sorted(glob.glob(os.path.join(XML_DIR, '*.xml')))
    changed = 0
    for f in files:
        src = open(f, encoding='utf-8').read()
        dst = process(src)
        if dst != src:
            b = os.path.join(BACKUP, os.path.basename(f))
            if not os.path.exists(b):
                shutil.copy2(f, b)
            open(f, 'w', encoding='utf-8', newline='\n').write(dst)
            changed += 1
    print('files changed: %d / %d' % (changed, len(files)))
    print('counts:', counts)

if __name__ == '__main__':
    main()
