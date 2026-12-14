# -*- coding: utf-8 -*-
"""Execute representative converted queries against the real PG instance."""
import os, subprocess, pgserver, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATADIR = os.path.join(HERE, 'pgdata')
BIN = os.path.join(os.path.dirname(pgserver.__file__), 'pginstall', 'bin')
srv = pgserver.get_server(DATADIR, cleanup_mode=None)

def psql(sql):
    cmd = [os.path.join(BIN, 'psql.exe'), '-v', 'ON_ERROR_STOP=1', '-X', '-q',
           '-t', '-A', '-d', srv.get_uri('jsh_erp'), '-c', sql]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    return p.returncode, p.stdout.strip(), p.stderr.strip()

CASES = [
    ("coalesce+bit+date", "select count(*) from jsh_depot_head dh where coalesce(dh.delete_flag,'0')!='1' and dh.oper_time >= '2020-01-01' and dh.oper_time <= '2030-01-01';"),
    ("bit true", "select count(*) from jsh_supplier s where s.enabled = TRUE;"),
    ("bit false", "select count(*) from jsh_supplier s where s.enabled = FALSE;"),
    ("string num default_flag", "select count(*) from jsh_material_extend me where me.default_flag='1';"),
    ("ilike", "select count(*) from jsh_supplier s where s.supplier ILIKE '%a%';"),
    ("limit offset", "select id from jsh_depot_head order by id desc limit 10 offset 0;"),
    ("date_format", "select to_char(dh.oper_time,'YYYY-MM-DD HH24:MI:SS') from jsh_depot_head dh limit 1;"),
    ("date_format ymd", "select to_char(cast('2024-03-05' as timestamp),'YYMMDD');"),
    ("group_concat/string_agg", "select jsh_depot_item.header_id, string_agg(concat(jsh_material.name,' ',coalesce(jsh_material.standard,''),' ',coalesce(jsh_material.model,''),' ',coalesce(jsh_material.color,'')), ',') as materialsList from jsh_depot_item left join jsh_material on jsh_depot_item.material_id=jsh_material.id and coalesce(jsh_material.delete_Flag,'0')!='1' where coalesce(jsh_depot_item.delete_flag,'0')!='1' group by jsh_depot_item.header_id limit 5;"),
    ("find_in_set/position", "select count(*) from jsh_depot_head dh where position(','||'tom'||',' in ','||coalesce(dh.sales_man,'')||',') > 0;"),
    ("user alias fixed - count", "select count(u.id) from jsh_user u where 1=1 and coalesce(u.delete_flag,'0')!='1';"),
    ("user alias fixed - list", "select u.id,u.username from jsh_user u left join jsh_orga_user_rel rel on u.id=rel.user_id and coalesce(rel.delete_flag,'0')!='1' left join jsh_organization org on rel.orga_id=org.id and coalesce(org.delete_flag,'0')!='1' where 1=1 and coalesce(u.delete_flag,'0')!='1' order by rel.user_blng_orga_dspl_seq,u.id desc limit 5;"),
    ("subquery limit 1 + concat", "select tb.*, (select r.id from jsh_user_business ub left join jsh_role r on ub.value=concat('[',r.id,']') and coalesce(r.delete_flag,'0')!='1' where ub.type='UserRole' and ub.key_id = cast(tb.id as varchar) limit 1) roleId from (select u.id,u.username from jsh_user u) tb limit 5;"),
    ("update alias set unqualified", "begin; update jsh_user u set weixin_open_id = 'x' where u.id=-1; rollback;"),
    ("update alias set null", "begin; update jsh_depot_head dh set account_id = null where dh.id=-1; rollback;"),
    ("group by pk functional dep", "select dh.id, dh.number, dh.type from jsh_depot_head dh group by dh.id order by dh.id limit 3;"),
    ("having sum", "select header_id, sum(basic_number) from jsh_depot_item group by header_id having sum(basic_number)>0 limit 3;"),
    ("string_agg empty", "select string_agg(x,',') from (select 'a' x union all select 'b') t;"),
    ("char(1) compare", "select count(*) from jsh_orga_user_rel where delete_flag != '1';"),
]

ok = fail = 0
for name, sql in CASES:
    rc, out, err = psql(sql)
    if rc == 0:
        ok += 1
        print('PASS %-32s -> %s' % (name, out[:60].replace('\n', ' ')))
    else:
        fail += 1
        print('FAIL %-32s -> %s' % (name, err.split('\n')[0][:160]))
print('\nTOTAL pass=%d fail=%d' % (ok, fail))
srv.cleanup()
