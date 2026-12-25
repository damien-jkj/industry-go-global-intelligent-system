# 远航数据链路复验

适用于 macOS、Python 3.12、Node.js 和本机 MySQL 8.0。按项目根目录的锁定依赖构建。常规部署及 Windows 配置见[项目说明](../README.md)。下列步骤从干净副本的仓库根目录开始。

## 1. 安装并测试

```sh
cd 04_Backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_isolated_mysql.py
```

若使用 uv，可将前两条 Python 安装命令替换为 `uv venv --python 3.12 .venv` 和 `uv pip sync --python .venv/bin/python requirements.lock.txt`。测试使用隔离数据库。MySQL 脚本需要可运行的 mysqld，默认目录为 `/opt/homebrew/opt/mysql@8.0`，其他安装位置用 `MYSQL_TEST_BASE` 指向包含 bin/mysqld 的目录。请使用普通用户运行。

脚本在临时目录启动仅 Unix socket 可用的实例，验证重复导入、年度快照同步、版本冲突及计划任务。关闭时删除临时实例。不要使用 Python 的 -O 选项。

## 2. 构建并启动独立预览

```sh
cd ../05_Frontend
npm ci
VITE_USE_BACKEND=true VITE_API_BASE_URL=/api npm run build
cd ../04_Backend
.venv/bin/python scripts/preview_isolated.py --port 8173
```

访问 [临时预览](http://127.0.0.1:8173/)，用根目录 README 中的演示账号登录。前端和 API 共用一个端口。预览使用新建临时 MySQL，关闭模型且不启动定时任务。手动联网采集仍会访问外部站点。用 Ctrl+C 停止，预览期间的业务修改随实例释放。正式数据请使用正常部署流程。

## 3. 验收边界

- 进入决策实验室，选泰国和印度尼西亚，标准模式查看 2025 年电动乘用车销量。当前初始资料包分别为 138,000 和 115,300 辆。严格模式只用已人工复核资料，初始为空。探索模式可见待核验资料。
- 管理员可在资料更新中心查看官方栏目及原文读取记录。未运行时不得把空记录显示成采集成功。资料审核内补入本地资料包应跳过已有记录。
- 统计规则只放行通过检查的四类年度指标，不确认法规或商品准入。关闭模型时不验证回答质量。分析报告仍为固定示例，不能用来证明动态报告已交付。
- 本地验收目录、外部网页快照、测试库、个人看板及密钥不随仓库分发。提交版本以 `git rev-parse HEAD` 为准。
