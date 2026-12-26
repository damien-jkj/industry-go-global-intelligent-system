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
.venv/bin/python scripts/preview_isolated.py --report-snapshots --port 8173
```

参数 `--report-snapshots` 从随仓库提供的年度文件加载两国的充电与进口数据。省略此参数时，这些演示值可能为空。

访问 [临时预览](http://127.0.0.1:8173/)，用根目录 README 中的演示账号登录。前端和 API 共用一个端口。预览使用新建临时 MySQL，关闭模型且不启动定时任务。手动联网采集仍会访问外部站点。用 Ctrl+C 停止，预览期间的业务修改随实例释放。正式数据请使用正常部署流程。

## 3. 验收边界

- 进入决策实验室，选泰国和印度尼西亚，标准模式查看 2025 年电动乘用车销量。当前初始资料包分别为 138,000 和 115,300 辆。严格模式只用已人工复核资料，初始为空。探索模式可见待核验资料。
- 管理员可在资料更新中心查看官方栏目及原文读取记录。未运行时不得把空记录显示成采集成功。资料审核内补入本地资料包应跳过已有记录。
- 统计规则只放行通过检查的四类年度指标，不确认法规或商品准入。关闭模型时不验证回答质量。模型关闭时可以生成、更新和导出规则报告。按[演示步骤](../01_Docs/delivery/演示与复验.md)核实版本及数据范围。
- 本地验收目录、外部网页快照、测试库、个人看板及密钥不随仓库分发。提交版本以 `git rev-parse HEAD` 为准。

## E6 持续采集验证

在 04_Backend 中使用项目虚拟环境。下面的隔离检查不会启用日常数据库的采集计划。

```sh
python scripts/check_scheduler.py
python -m pytest -q tests/test_scheduler_cycle.py tests/test_round1_academic.py tests/test_academic.py tests/test_updates.py tests/test_watch_settings.py tests/test_round1_official.py
```

第一条命令启动仅使用本地套接字的临时 MySQL，主动将两个任务设为到期三次。用模拟网页和 HTTP 响应检验原文基线、变更、未变、学术索引 429 后恢复、去重和租约释放。每轮立即再轮询，应为空。它不代表连续运行三天，也不证明第三方服务已恢复。调度进程遇到 SQLAlchemy 轮询故障会等待下一轮；单次运行遇到读取失败或任务失败会返回非零退出码。

联网抽样可单独运行 `python scripts/probe_academic.py`，或用 `--provider datacite` 指定平台。每个平台在独立临时 SQLite 中查询泰国电动车消费需求，取 2025–2026 年首页，使用匿名访问，禁用模型。新增数仅表示该平台对本次种子库新增的待审候选，不能跨平台直接相加为唯一论文数。HTTP 429 后等下个计划周期，避免密集重试。HTTP 503 表示当次不可用，不能记为零命中。

定期任务仅覆盖已启用的资料原文、可自动访问的官方栏目及学术平台。年度统计同步、充电及进口快照入库和品牌价格复查需单独执行，参见 [统计数据说明](data/STATISTICS.md)。调度器进程在运行并不表示有已启用计划。

## F5 问答、研判与两版报告的模型验收

在 04_Backend 使用项目虚拟环境。默认命令不访问模型服务，用临时 SQLite、内置演示资料和模拟模型跑完整链路。结束后释放临时库，不读取日常报告。标准输出为 JSON，适合重定向到本机仓库外的文件。

```sh
.venv/bin/python scripts/check_model_workflow.py
```

核对 `mode=offline`、`stage=complete`、`provider_requests=0`。模拟结果仅检查流程。泰国销量问题要求送入模型的同一条资料包含 2024 年 80,400 辆和 2025 年 138,000 辆，这两个值来自随仓库分发的统计快照。快照变更时先复核口径和基准。检索编号见 attempts，实际引用见 reviews。

真实运行需要独立授权、可用账号、已确认的费用范围和在当前终端配置的 `DEEPSEEK_API_KEY`、`LLM_MODEL`。不要把密钥写进代码、报告或命令参数。本脚本只支持默认 DeepSeek 地址。显式选择真实模式将仅在验收进程中启用模型，无须改日常服务。以下选项会产生外部请求和潜在费用。

| 追加参数 | 最大上游请求数 | 测试内容 |
|---|---:|---|
| `--live qa` | 1 | 泰国年度销量问答 |
| `--live decision` | 1 | 单独决策研判 |
| `--live fleet` | 1 | 仅车队试销首版报告 |
| `--live reports` | 2 | 首版及售后条件变更 |
| `--live all` | 4 | 问答、决策研判、车队试销、同一车队新增售后约束 |

每次选一种，多次执行会累计请求。每场景最多一次请求，问答、研判的输出上限各为 3,200 tokens，每版报告为 1,500 tokens，输入消息正文合计超过 32,000 字符则停止。字符数不是计费 token 数。失败中止后续场景，不自动追加付费重试。脚本会提交公开资料片段和固定模拟企业条件，输出包含生成文本与来源，保存在本机供复核。缺失的用量字段不算零，金额以服务商账单为准。

人工复核时，逐条检查问答是否区分销量与注册量、年份及单位，研判是否把销量误作供需缺口，政策是否误用过期优惠。比对两版报告的销量、政策和来源是否保持一致，新增售后约束后有没有给出可执行的维修覆盖或服务合作建议。只改变措辞不足以通过。脚本输出的 `quality=unrated` 表示仍待人工评定，`sales_series_cited` 和 `business_text_changed` 只作提示。

### 对照两版解读

仅验证报告可选用 `--live reports`。先用固定样例“拟向曼谷车队试销”生成首版，再仅补充“尚无当地售后伙伴”。两版都明确授权发送本版说明，不含报价。脚本会核对报告归属版本、重复读取的一致性和两版市场指标与筛查结果。核验业务建议时，检查新版是否指出售后承接方、备件安排和可检查的履约条件。关注模型是否超出统计口径，尤其是全国销量不能单独确定细分需求，进口总额也不能代替企业预算。

`normalized` 记录解析时是否处理了单层包装或栏目名格式差异。这个过程只整理可唯一识别的字段，不补写缺失栏目。遇到重复、缺项或来源不合规，当前解读不会保存。输出中的 `quality` 默认为 unrated，需要另行核对原文和业务判断。
