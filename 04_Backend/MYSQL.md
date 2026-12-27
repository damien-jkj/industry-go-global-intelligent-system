# MySQL 运行与迁移

应用存储已切换 MySQL 8 + SQLAlchemy + PyMySQL。APP_DB_PATH 不再生效。
APP_TEST_SQLITE_URL 仅用于隔离测试，不要设置在实际运行环境；没有 MySQL 配置时不会自动回退 SQLite。

本机已检测到 MySQL80 正在运行，但尚无可用凭据，尚未完成真实 MySQL 验证。

## 1. 创建数据库与专用用户

使用 MySQL Workbench 或 `mysql -u root -p` 登录后执行（替换密码占位）：

```sql
CREATE DATABASE go_global CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER 'go_global'@'localhost' IDENTIFIED BY '替换为自己的强密码';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES ON go_global.* TO 'go_global'@'localhost';
```

账号已存在时请核对现有授权，不要删库或覆盖用户。运行初期自动创建 users、sessions、sources、revisions 四张表。

## 2. 在后端启动终端配置

```powershell
cd D:\软工管\04_Backend
$env:MYSQL_HOST = 'localhost'
$env:MYSQL_PORT = '3306'
$env:MYSQL_DATABASE = 'go_global'
$env:MYSQL_USER = 'go_global'
$secure = Read-Host 'MySQL 密码' -AsSecureString
$env:MYSQL_PASSWORD = [System.Net.NetworkCredential]::new('', $secure).Password
$env:APP_DEMO_ACCOUNTS = '1'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

环境变量只作用于当前终端及子进程；密码不写入 Git。前端启动方式不变。
资料首次从 JSON 导入，之后保留数据库修改；并发修改使用 SELECT FOR UPDATE 与版本号校验，失败自动回滚。

## 3. 已有 SQLite 数据

本次检查 data 目录只有 sources.json，未发现默认 application.sqlite3；若之前用 APP_DB_PATH 指定了其他位置，先停旧服务，确认文件路径。
在首次启动 MySQL 应用之前，对空目标执行：

```powershell
.\.venv\Scripts\python.exe scripts/migrate_sqlite.py --sqlite '原数据库完整路径'
```

工具只读打开旧文件，复制用户密码哈希、资料和历史版本，单事务导入并核对行数；目标有数据则拒绝覆盖。不迁移旧登录会话，完成后重新登录。

## 验证边界

普通 pytest 使用显式隔离 SQLite 测试 SQLAlchemy 公共逻辑，不构成 MySQL 集成验收。
真实 MySQL 需配置上述凭据后验证登录、中文资料、版本更新、重启持久化与并发版本冲突。
