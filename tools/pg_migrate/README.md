# tools/pg_migrate

jshERP MySQL → PostgreSQL 17 迁移与校验脚本（可选保留，不影响运行）。

| 脚本 | 作用 |
|---|---|
| `convert_schema.py` | 读取 `jshERP-boot/docs/jsh_erp.sql`，生成 PG17 脚本 `jshERP-boot/docs/jsh_erp_pg.sql`（DDL/数据/注释/索引/identity/setval） |
| `convert_mappers.py` | 批量改写 `mapper_xml/*.xml` 的 MySQL 方言（IFNULL→COALESCE、DATE_FORMAT→to_char、GROUP_CONCAT→string_agg、FIND_IN_SET→position、LIMIT a,b→LIMIT b OFFSET a、LIKE→ILIKE、bit 比较、字符串-数字比较）；原文件备份到 `backup_mapper_xml/` |
| `audit_type_mismatch.py` | 静态扫描“字符串列 vs 数值列”比较等 PG 隐式转换隐患 |
| `validate_sql_syntax.py` | 用 pglast（PostgreSQL 语法解析器）批量解析 Mapper 中的 SQL |
| `validate_load.py` / `smoke_test.py` | 用内置 pgserver 快速导入并跑查询冒烟 |
| `validate_pg17.py` | 用真实 PostgreSQL 17.5 二进制：initdb→建库→导入→19 条查询/DML 验证（本次结果 19/19 通过） |

> `validate_pg17.py` 需要把 PostgreSQL 17 的 Windows 便携包解压到 `tools/pg_migrate/pg17/pgsql/`（本次验证后已删除约 830MB 二进制，按需重新下载即可）。
> 若重新生成 schema，先确保 `docs/jsh_erp.sql`（MySQL 原始导出）存在。
