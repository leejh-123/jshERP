# -*- coding: utf-8 -*-
"""Validate converted schema + representative queries on real PostgreSQL 17.5 binaries."""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, 'pg17', 'pgsql', 'bin')
DATA = os.path.join(HERE, 'pg17data')
LOG = os.path.join(HERE, 'pg17_server.log')
SCHEMA = os.path.join(HERE, '..', '..', 'jshERP-boot', 'docs', 'jsh_erp_pg.sql')
SCHEMA = os.path.abspath(SCHEMA)
PORT = '55433'

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', **kw)

def psql(sql, db='jsh_erp', path=None):
    cmd = [os.path.join(BIN, 'psql.exe'), '-h', '127.0.0.1', '-p', PORT, '-U', 'postgres',
           '-d', db, '-v', 'ON_ERROR_STOP=1', '-X', '-q', '-t', '-A']
    if path:
        cmd += ['-f', path]
    else:
        cmd += ['-c', sql]
    p = run(cmd)
    return p.returncode, p.stdout.strip(), p.stderr.strip()

if not os.path.isdir(DATA):
    print('initdb...')
    p = run([os.path.join(BIN, 'initdb.exe'), '-D', DATA, '-U', 'postgres', '-A', 'trust',
             '--encoding=UTF8', '--locale=C'])
    print('initdb rc', p.returncode, p.stderr[-500:])
    if p.returncode != 0:
        sys.exit(1)

# start (do not capture: postgres child may keep the pipe open)
p = subprocess.run([os.path.join(BIN, 'pg_ctl.exe'), '-D', DATA, '-l', LOG, '-o', '-p ' + PORT, '-w', 'start'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('start rc', p.returncode, flush=True)
time.sleep(1)

rc, out, err = psql('select version();', db='postgres')
print('version:', out.strip() or err.strip())

psql('DROP DATABASE IF EXISTS jsh_erp;', db='postgres')
rc, out, err = psql("CREATE DATABASE jsh_erp WITH ENCODING 'UTF8' TEMPLATE template0;", db='postgres')
print('create db rc', rc, err)

rc, out, err = psql('', path=SCHEMA)
print('load rc', rc)
if rc != 0:
    print('LOAD ERROR:', err[-2500:])
else:
    print('load OK')

CASES = [
    ("coalesce+date", "select count(*) from jsh_depot_head dh where coalesce(dh.delete_flag,'0')!='1' and dh.oper_time >= '2020-01-01' and dh.oper_time <= '2030-01-01';"),
    ("bit true", "select count(*) from jsh_supplier s where s.enabled = TRUE;"),
    ("string default_flag", "select count(*) from jsh_material_extend me where me.default_flag='1';"),
    ("ilike", "select count(*) from jsh_supplier s where s.supplier ILIKE '%a%';"),
    ("limit offset", "select id from jsh_depot_head order by id desc limit 10 offset 0;"),
    ("date_format", "select to_char(dh.oper_time,'YYYY-MM-DD HH24:MI:SS') from jsh_depot_head dh limit 1;"),
    ("date_format ymd", "select to_char(cast('2024-03-05' as timestamp),'YYMMDD');"),
    ("string_agg", "select jsh_depot_item.header_id, string_agg(concat(jsh_material.name,' ',coalesce(jsh_material.standard,'')), ',') from jsh_depot_item left join jsh_material on jsh_depot_item.material_id=jsh_material.id and coalesce(jsh_material.delete_Flag,'0')!='1' where coalesce(jsh_depot_item.delete_flag,'0')!='1' group by jsh_depot_item.header_id limit 5;"),
    ("position find_in_set", "select count(*) from jsh_depot_head dh where position(','||'tom'||',' in ','||coalesce(dh.sales_man,'')||',') > 0;"),
    ("user alias", "select count(u.id) from jsh_user u where 1=1 and coalesce(u.delete_flag,'0')!='1';"),
    ("key_id cast", "select count(*) from jsh_user_business ub join jsh_user u on ub.key_id = cast(u.id as varchar) where ub.type='UserRole';"),
    ("update alias", "begin; update jsh_user u set weixin_open_id='x' where u.id=-1; rollback;"),
    ("update alias null", "begin; update jsh_depot_head dh set account_id=null where dh.id=-1; rollback;"),
    ("group by pk", "select dh.id, dh.number from jsh_depot_head dh group by dh.id limit 3;"),
    ("stringtype unspecified", "select '1'::smallint as v;"),
    ("insert identity bool", "begin; insert into jsh_account (name,enabled,is_default,tenant_id,delete_flag) values ('t',true,false,63,'0') returning id; rollback;"),
    ("insert smallint", "begin; insert into jsh_user (username,login_name,password,status,ismanager,isystem,tenant_id,delete_flag) values ('t','t','t',0,1,0,63,'0') returning id; rollback;"),
    ("insert header identity", "begin; insert into jsh_depot_head (type,number,tenant_id,delete_flag) values ('x','n1',63,'0') returning id; rollback;"),
    ("sequence after seed", "begin; insert into jsh_account (name,tenant_id,delete_flag) values ('seqtest',63,'0') returning id; rollback;"),
]
ok = fail = 0
for name, sql in CASES:
    rc, out, err = psql(sql)
    if rc == 0:
        ok += 1; print('PASS %-22s %s' % (name, out[:50].replace('\n', ' ')))
    else:
        fail += 1; print('FAIL %-22s %s' % (name, err.split('\n')[0][:160]))

rc, out, err = psql("select count(*) from information_schema.tables where table_schema='public';")
print('public tables:', out)
print('\nPG17 RESULT pass=%d fail=%d' % (ok, fail))

subprocess.run([os.path.join(BIN, 'pg_ctl.exe'), '-D', DATA, '-m', 'fast', '-w', 'stop'],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sys.exit(0 if fail == 0 else 2)
