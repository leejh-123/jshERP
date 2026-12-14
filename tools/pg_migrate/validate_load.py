# -*- coding: utf-8 -*-
import os, sys, subprocess, pgserver

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SCHEMA = os.path.join(ROOT, 'jshERP-boot', 'docs', 'jsh_erp_pg.sql')
DATADIR = os.path.join(os.path.dirname(__file__), 'pgdata')
BIN = os.path.join(os.path.dirname(pgserver.__file__), 'pginstall', 'bin')

os.makedirs(DATADIR, exist_ok=True)
srv = pgserver.get_server(DATADIR, cleanup_mode=None)
print('server uri:', srv.get_uri())

def run_psql(db, args):
    uri = srv.get_uri(db)
    cmd = [os.path.join(BIN, 'psql.exe'), '-v', 'ON_ERROR_STOP=1', '-X', '-q',
           '-d', uri] + args
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    return p.returncode, p.stdout, p.stderr

# version
rc, out, err = run_psql('postgres', ['-c', 'select version();'])
print(out.strip() or err.strip())

# recreate db
run_psql('postgres', ['-c', "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='jsh_erp';"])
run_psql('postgres', ['-c', 'DROP DATABASE IF EXISTS jsh_erp;'])
rc, out, err = run_psql('postgres', ['-c', 'CREATE DATABASE jsh_erp WITH ENCODING \'UTF8\';'])
print('create db rc', rc, err.strip())

# load schema
rc, out, err = run_psql('jsh_erp', ['-f', SCHEMA])
print('load rc', rc)
print('stdout tail:', out[-800:])
print('stderr tail:', err[-3000:])
if rc != 0:
    sys.exit(1)

# sanity queries
checks = [
    "select count(*) as tables from information_schema.tables where table_schema='public';",
    "select count(*) as users from jsh_user;",
    "select id, name, enabled, is_default from jsh_account order by id;",
    "select id, login_name, enabled from jsh_tenant order by id limit 5;",
    "select max(id) from jsh_function;",
]
for q in checks:
    rc, out, err = run_psql('jsh_erp', ['-c', q])
    print('QUERY', q, '=> rc', rc)
    print(out.strip());
    if err.strip(): print('ERR', err.strip())
srv.cleanup()
