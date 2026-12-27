# 远航 · 新能源汽车出海智能服务系统

远航帮助新能源汽车企业初筛海外市场。用户可以比较不同国家的销量、渗透率、充电设施和进口规模，追问某项判断的依据，并按商品、市场和预计进口月份生成报告。可补充业务条件、回看历史版本并导出 JSON。

[终期演示路线与独立验收](01_Docs/delivery/演示与复验.md) · [课程证据索引](01_Docs/delivery/README.md)

当前版本面向本地开发与课程演示。市场目录包含 **60 个国家和地区**，各国的统计年份和指标覆盖度不同。系统只处理新能源汽车业务，历史库中的其他行业记录保留原标签。

[关税数据更新与核查](04_Backend/TARIFF_PIPELINE.md) · [组员个人密钥演示（免配置 MySQL）](04_Backend/TEAM_DEMO.md) · [快速启动](#快速启动) · [模型配置](#模型配置) · [数据库与数据发布](#数据库与数据发布) · [测试与排错](#测试与排错) · [提交到-github](#提交到-github)

[macOS 隔离复验与临时预览](04_Backend/REPRODUCE.md)

## 功能与权限

| 入口 | 主要用途 | 使用角色 |
| --- | --- | --- |
| 首页 | 进入市场研究、问答和报告工作区 | 全部 |
| 决策实验室 | 扫描产业结构、市场容量和供需线索，比较年度指标，检查缺项和来源冲突，进行情景试算 | 全部 |
| 智能问答 | 按国家和行业提问，查看结论、引用及待核验事项，继续追问 | 全部，生成回答需配置模型 |
| 出海分析报告 | 生成规则报告、比较版本变化，可选 AI 解读。企业说明和报价分别授权，回看已存解读不再次调用模型 | 全部 |
| 数据维护 | 核对年度缺口和补数清单，管理员可发起统计同步和论文补采 | 研究分析员、管理员 |
| 论文审核评测 | 按版本盲标、回放及复查误判，须连接后端 | 管理员 |
| 资料审核 | 查看出处，修订摘要和复核状态，追溯历史版本 | 研究分析员、管理员 |
| 资料更新中心 | 发现官方资料、检索论文、同步统计数据、运行审核和跟踪任务 | 管理员 |
| 账号与角色 | 查看角色相关信息，具体操作能力以服务端接口为准 | 管理员 |

决策实验室默认比较泰国与印度尼西亚。展开「调整范围与关注点」更改比较市场并重新扫描。顶部「目标市场」决定商品准入、专题试算、AI 研判和报告的国家。统计年度用于图表和报告，AI 研判使用本次扫描的跨年资料。点击生成研判会发送企业关注点及匹配资料并产生模型费用。

**示例任务**　选择泰国、德国和巴西，在决策实验室比较同一年份的销量与新车销售占比。打开引用核对年份，再在智能问答中提问“我们准备先用整车出口测试泰国市场。哪些数据支持这个选择？哪些信息仍不足以判断是否应该在当地组装？” 复核时分开看销量、注册量和进口额，避免把三个指标相加。

## 系统架构

```mermaid
flowchart LR
  UI[Vue 3 工作空间] -->|HTTP /api| API[FastAPI]
  API --> Q[问题预处理与证据检索]
  API --> M[市场扫描和指标分析]
  API --> C[采集与审核任务]
  S[独立定时进程] --> C
  C --> E[官方站点 / 学术索引 / 统计源]
  C --> L[DeepSeek / 千问]
  Q --> L
  C --> DB[(MySQL)]
  Q --> DB
  M --> DB
  F[本地资料包] --> DB
```

| 路径 | 职责 |
| --- | --- |
| `01_Docs/`、`02_Meeting_Minutes/`、`03_Data_and_AI/` | 项目文档、会议记录和数据研究说明 |
| `04_Backend/app/main.py`、`routes.py`、`store.py`、`database.py` | API 入口、认证、资料版本与 SQLAlchemy 表定义 |
| `04_Backend/app/academic_*.py`、`discovery_*.py`、`job_control.py` | 学术与官方来源采集、候选去重、任务停止和异常恢复 |
| `04_Backend/app/statistics_agent.py`、`market_agent.py`、`research_loop.py` | 指标同步、多源比对、市场排序和缺项补采 |
| `04_Backend/app/query_preprocess.py`、`qa_service.py`、`answer_synthesis.py` | 提问预处理、资料匹配、生成与引用处理 |
| `04_Backend/data/`、`scripts/`、`tests/` | 种子资料、年度快照、运维脚本和自动测试 |
| `05_Frontend/src/main.js`、`Portal.vue`、`api.js` | Vue 入口、角色导航、Axios 和会话恢复 |
| `05_Frontend/src/DecisionLab.vue`、`EvidenceQA.vue`、`UpdateCenter.vue` | 决策分析、对话及资料更新页面 |

## 快速启动

以下以 Windows PowerShell 为例，从克隆后的项目根目录开始。用两个终端分别运行后端和前端。先完成无模型启动，验证登录与资料读取，再按需启用付费服务。

| 软件 | 本地开发参考 | 说明 |
| --- | --- | --- |
| Python | 3.12.4 | FastAPI、Uvicorn、SQLAlchemy、PyMySQL、httpx、pypdf |
| MySQL | 8.x | 本机服务监听 3306，使用 utf8mb4 |
| Node.js / npm | 24.14.0 / 11.9.0 | Vue 3、Vite、Element Plus、ECharts、Axios |
| Git | 本地命令行 | 克隆项目和管理版本 |

这些版本是开发参考。依赖以 `requirements.lock.txt` 和 `package-lock.json` 为准。仓库根目录应能看到 `04_Backend` 和 `05_Frontend`。

### 1. 准备 MySQL

在 MySQL Workbench 或 `mysql -u root -p` 中用有建库权限的账号执行。先把占位符替换为本机独立密码。已有数据库时先确认用户名、主机及授权，跳过已完成的步骤。

```sql
CREATE DATABASE IF NOT EXISTS go_global
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER 'go_global'@'localhost' IDENTIFIED BY '<替换为本机强密码>';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES
  ON go_global.* TO 'go_global'@'localhost';
```

### 2. 终端 A 安装后端并初始化数据

```powershell
Set-Location .\04_Backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

若本机没有 `py` 启动器，确认 `python --version` 后使用 `python -m venv .venv`。若锁定依赖在当前平台不可用，可在新的虚拟环境里用 `requirements.txt` 安装兼容范围并重新运行测试。

```powershell
$env:MYSQL_HOST = 'localhost'
$env:MYSQL_PORT = '3306'
$env:MYSQL_DATABASE = 'go_global'
$env:MYSQL_USER = 'go_global'
$env:MYSQL_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'MySQL 密码' -AsSecureString)).Password
$env:APP_DEMO_ACCOUNTS = '1'
$env:LLM_ENABLED = '0'
$env:TRUST_V5 = '0'
Remove-Item Env:APP_TEST_SQLITE_URL -ErrorAction SilentlyContinue

.\.venv\Scripts\python.exe scripts\import_seed.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`import_seed.py` 按 ID 补充缺失资料并创建初始版本。已有记录不会被覆盖。若返回 `added=0`，查看 `skipped` 和 `seed_total` 判断资料是否已经存在。首次通过应用访问空资料表也会触发初始化。

后端读取进程环境变量，**不会自动读取后端 .env 文件**。重新打开终端后需要重新配置。改动模型配置或切换数据库后要重启 API 和独立调度进程。

### 3. 终端 B 启动前端

```powershell
Set-Location .\05_Frontend
npm.cmd ci
$env:VITE_USE_BACKEND = 'true'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api'
npm.cmd run dev -- --port 5173 --strictPort
```

打开 [远航工作空间](http://127.0.0.1:5173)。也可以把以下两行保存到 `05_Frontend/.env.local` 后重启 Vite。`VITE_` 变量会打包到浏览器，禁止放入任何密钥。

```dotenv
VITE_USE_BACKEND=true
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

本地 Vite 未设置 API 代理。后端允许的开发来源是 `http://127.0.0.1:5173` 和 `http://localhost:5173`。如需改端口，应同时调整 `app/main.py` 的 CORS 配置。

### 4. 登录与自检

仅限隔离的本机演示库。启用 `APP_DEMO_ACCOUNTS=1` 后，应用首次访问存储时会为缺失的 `enterprise`、`analyst`、`admin` 分别创建企业用户、研究分析员和管理员，初始演示密码均为 `Demo123!`。已有账号不会重置。关闭开关不会删除已创建的账号。不要将演示库暴露到公网。

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/health'
(Invoke-RestMethod 'http://127.0.0.1:8000/api/sources?page=1&page_size=1').total
```

- 第一条只验证 API 进程响应。健康接口中的 `model_enabled` 是固定值。
- 第二条实际读取数据库，返回当前行业的资料总数。登录后打开决策实验室，选择市场并执行扫描。
- [交互接口文档](http://127.0.0.1:8000/docs) 可查看请求结构。登录后请求 `GET /api/model/status` 查看模型配置，实际可用性仍需用一条真实请求验证。
- 连接后端时，登录令牌保存在当前标签页的 sessionStorage 中。刷新后通过 /auth/me 核验身份和角色，回到首页。登录后 1 小时过期，刷新不会续期。退出或收到当前会话的 401 时清除令牌。浏览器禁用存储时仅保留内存会话。未保存的表单和补数进度不会随登录恢复。

## 模型配置

市场扫描、商品筛查、基础报告和版本差异无需模型。智能问答、决策实验室的 AI 研判和报告 AI 解读共用问答模型配置。报告解读单独保存，见[报告工作流](04_Backend/README.md)。[隔离验收脚本](04_Backend/REPRODUCE.md)默认模拟模型，真实模式另行启用并可能计费。

在终端 A 停止 Uvicorn 后执行以下命令，再用上面的命令启动。只需问答时先配置第一组。模型名和服务地址是项目代码中的默认值，请按账户实际开通的模型和区域调整。

```powershell
$env:LLM_ENABLED = '1'
$env:LLM_BASE_URL = 'https://api.deepseek.com'
$env:LLM_MODEL = 'deepseek-flash'
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'DeepSeek Key' -AsSecureString)).Password
```

双模型论文审核还需要设置以下变量。

```powershell
$env:TRUST_V5 = '1'
$env:QWEN_BASE_URL = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
$env:QWEN_MODEL = 'qwen-plus'
$env:DASHSCOPE_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host '千问 Key' -AsSecureString)).Password
```

| 配置项 | 作用 |
| --- | --- |
| `QWEN_API_KEY` | 千问备用变量，优先使用非空的 `DASHSCOPE_API_KEY` |
| `TRUST_PAGES=1` | 与 `TRUST_V5=1` 配合，为符合条件且已生成摘要的官方页面启用额外审核 |
| `ACADEMIC_CONTACT_EMAIL` | 学术请求联系邮箱，按采集平台要求配置 |
| `OPENALEX_API_KEY`、`SEMANTIC_SCHOLAR_API_KEY` | 对应索引的访问凭据，独立于模型密钥 |
| `APP_TEST_SQLITE_URL` | 隔离测试专用，实际运行时应移除，设置后会优先于 MySQL |

模型适配器会追加 `/chat/completions`。开启双模型后，论文初评与复核可能分别计费。统计采集有单独的双模型选项，普通问答也不会因启用论文双审就必然调用千问。先测试一篇，检查任务详情和两家服务商的调用记录。提交前确认问题、摘要和资料片段允许发送到外部服务。

## 采集、审核与决策

### 统计与市场分析

1. 用管理员账号打开资料更新中心，在统计采集区域选择市场并检查缺项。首次演示先用本地校验。使用本地充电点表时选中对应同步选项，确认 `04_Backend/data/iea_ev.csv` 存在。
2. 系统按市场、年份和指标检查已有值。OWID 提供销量、保有量和占比等序列，马来西亚 JPJ 提供注册数据，UN Comtrade 快照提供 HS 870380 进口额。双模型校验跳过本地文件和快照。
3. 在决策实验室选择同一年份，查看电动乘用车销量、新车销量占比、公共充电接口、纯电注册量、保有量、在用汽车占比和纯电乘用车进口额。缺失值保持为空。公共接口数不能直接视为站点数。
4. `market_agent.py` 识别同源转载，检查统计范围和数值差异，对可比较数据进行熵权 TOPSIS 排序和敏感性分析。IEA 与 OWID 转引同一统计时按同源处理。排序受样本、年份、权重和缺项影响，只用于初筛。
5. `research_loop.py` 按缺项扩展检索词，保留地理与行业约束。仍找不到可靠资料时，保留缺口。供需缺口需要同一范围、期间和单位下的供给与需求数据。

### 论文与官方资料

- 学术检索可使用 Crossref、OpenAlex、Semantic Scholar、arXiv、DataCite 等平台。按国家、研究方向、时间和关键词限制范围。可用摘要和全文权限取决于原平台。预印本需保留来源标识。
- 本地 `local_rank.py` 用 TF-IDF 与类别中心对候选论文排序，帮助优先处理相关资料。最终准入仍取决于审核规则。
- 官方栏目发现、学术候选、已发布资料分别管理。发现新链接后需要核验来源和摘要，采集条数与正式库新增条数可能不同。
- 单模型模式按书目信息、摘要证据、主题相关性、研究明确度和摘要忠实度评分，超过 60 分且无拦截项才可自动入库。
- 双模型模式沿用 `TRUST_V5` 开关。业务相关性、方法与对象、书目可追溯性、时效性、应用线索和完整性的默认权重依次为 30、20、15、15、10、10。缺失时效信息时按可用权重归一化，摘要忠实度单独把关。
- 双审总分达到 65 分可作为 B 级参考，达到 85 分且相关性分差不超过 20 分才可能为 A 级。两方忠实度均至少 80 分且相关性均至少 48 分时，相关性分差可放宽至 45 分。超过 20 分的此类记录最多为 B 级。忠实度分差超过 20 分或存在其他风险时仍需人工复核。
- 千问失败时可保留初评，排查后选择“仅补审失败记录”。若旧记录已完成双审，但被旧门槛或相关性分差拦下，可在 AI 审核中展开“旧评分本地重新分流”，检查后逐篇确认。该功能复用旧评分，不调用模型，并保留原审核事件。

### 可选的本地语义补查

在 `04_Backend` 的后端 Python 环境中执行以下命令。安装脚本需要 curl。脚本从 [Xenova 的多语言 MiniLM 仓库](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) 获取量化模型和分词器，合计约 135 MB。文件经 SHA-256 校验后存到用户目录下的 `.cache/yuanhang/minilm-v1`，不提交到 Git。

```sh
python -m pip install -r requirements-semantic.txt
python scripts/setup_semantic.py
python -m scripts.eval_semantic
```

- 安装后重启后端并刷新网页。智能问答默认勾选「语义补查」，可手动关闭。未安装时仍可使用关键词检索。其他客户端调用 `/api/qa` 需显式指定 `strategy=lookup` 和 `semantic=true`。
- 先按国家、行业和审核范围筛选。针对单市场文字问题，用本地 ONNX 推理对标题和摘要编码，将向量相似度与关键词排名按加权倒数排名融合。最多增加两项相关阅读，单独返回在 `related`。它们不会替代直接证据或成为税率、资格、市场数字的计算依据。检索期间没有模型下载和外部请求。
- 只缓存最多 512 项资料向量，按准入后文本的摘要值更新。服务重启后按需重新编码，不缓存用户问题。数值直查、跨市场对比、指定税号与价格查询不需要向量补查。
- 评测集在 `04_Backend/tests/fixtures/retrieval_holdout.json`。使用项目自带资料、探索模式和 18 个固定问题，按直接来源在前、相关阅读在后的顺序统计前三项。评测衡量相关来源是否出现，不评估模型生成的结论。

### 问答与报告

- 回答方式旁的「复杂问题智能补查」默认开启。部分单市场进入问题会先请求一次 Flash 选择工具（最多 220 输出 tokens），再综合一次。关闭补查只保留综合，选择资料直查可完全停用付费问答。其他客户端需明确指定 `strategy=assisted` 和 `planning=true` 才启用规划。
- 后端环境变量 `QA_PROFILE` 可选 `flash`（默认，非思考）、`thinking`（Flash 思考）或 `pro`（Pro 思考）。后两者最多输出 6,000 tokens，耗时与费用可能增加。改动后重启 API。影响智能问答的综合步骤和决策实验室中手动触发的 AI 市场研判。
- 在 04_Backend 执行 `python -m scripts.compare_qa` 只生成测试输入。添加 `--live` 会对四道公开样题的三种配置发起最多 12 次付费请求，输出逐题 JSON 行。accepted 代表通过结构和引用等校验，不是准确率。


[智能问答架构改造方案与模型对照计划](04_Backend/QA_ARCHITECTURE.md)（已实现年度证据统一、单市场受限工具调度和模型对照）

- 已配置问答密钥时，页面默认使用 DeepSeek 智能分析（`strategy=assisted`），发送即可能计费。输入框下方可切换为免费的资料直查（`strategy=lookup`），未配置时自动使用直查。每轮先按资料范围筛选，查询年度指标，计算同口径同比和两国差值。输入「泰国 2025 年电动车卖了多少辆」，可继续追问「那印尼呢」「那 2024 年呢」。页面最多带回三轮对话，历史回答不作为依据。资料更新后下次查询重新读取，不进行模型训练或实时网页搜索。
- 「检索过程」列出国家、主题和命中方式。`04_Backend/app/qa_retrieval.py` 用行业词表展开口语表达，分别查标题、摘要和专用资料。首次命中的资料可触发一轮关联补查，例如先查印尼车辆登记，再根据登记材料中的车型试验证书查验车要求。匹配只在已选范围内进行。未使用向量模型，陌生表达和更长的推理链可能漏检。
- 试问「泰国 MG4 和 AION UT 分别卖多少钱」。车型表复用报告的品牌公开价格快照，区分标价、活动价和上路起价，严格模式不引用。再试「印尼车子怎么上牌，谁能进口」。缺少资料时可主动切到探索模式。中国—东盟整车原产与申报摘录仅在探索模式提供，缺失主链接的摘录不展示。直查资料超过五份时，需先缩小主题再做模型研判。
- 标准模式没有匹配政策时，可自行切换到探索模式查看待核验摘要。严格模式仅用人工复核资料。决策实验室的市场参考指标与实际供需差额分开，企业试算只反映输入假设。
- 单市场问题默认进入 DeepSeek 研判（`strategy=assisted`）。为问答和实验室手动研判启用时，在后端进程设置 `QA_DEEPSEEK_API_KEY`，无需打开全局模型开关。也可沿用已启用且使用 DeepSeek 默认地址的全局配置。不要提交密钥或在公开演示环境配置付费账户。智能分析发送时会向服务商发送问题、最近最多三轮对话和目标市场相关资料，默认使用 deepseek-flash，单次综合最多输出 3,200 tokens，不自动重试。直接调用接口也会产生费用。无目标国依据时不请求模型，模型异常时回退直查。旧客户端省略 strategy 沿用原逻辑。


`query_preprocess.py` 处理提问中的关键词和术语，`qa_service.py` 匹配资料，`answer_synthesis.py` 组织回答。阅读回答时区分目标国依据、跨国参考和推断。核对原始出处、采集期、政策生效时间和复核状态。仅有学术摘要时不能据此认定现行关税、认证资格或准入结果。

### 定时任务

先在资料更新中心保存更新计划。若要定时执行，另开一个终端，切换到 `04_Backend`，重新设置与 API 一致的数据库和模型变量。只运行一个调度进程，以下两种方式任选其一。

```powershell
# 只处理本轮到期任务
.\.venv\Scripts\python.exe scripts\run_updates.py --once

# 持续轮询，间隔至少 30 秒
.\.venv\Scripts\python.exe scripts\run_updates.py --poll-seconds 60
```

定时计划可能发出联网请求并调用模型。任务停止时先在页面请求停止，等待在途请求结束，核对任务记录后再退出进程。避免在批量采集时频繁重启开发服务。

## 数据库与数据发布

**克隆仓库后可以重建基础资料库。** 本机 MySQL 的新增记录、待审论文和历史版本不会随 Git 同步。MySQL 表由 SQLAlchemy 在访问和初始化时创建。已有库升级前应先备份，`create_all` 不能替代已有表的列变更迁移。

| 文件或数据 | 用途 | 发布建议 |
| --- | --- | --- |
| `04_Backend/data/markets.json` | 60 个市场的目录 | 保持与前端 `globalMarkets.json` 一致 |
| `04_Backend/data/sources.json` | 当前快照共 297 条，其中 266 条符合新能源汽车范围，含 230 条市场数据、28 条业务指引和 8 条政策公告 | 导入按业务范围过滤。公开前逐项检查来源、摘要、许可及署名 |
| `04_Backend/data/iea_ev.csv`、`ev_charging_points.parquet` | 公共充电接口数据及其上游表 | 记录年份、单位、加工步骤和原始来源 |
| `04_Backend/data/comtrade/*.json` | 2017–2025 年进口额快照 | 发布前核对原平台再分发条件 |
| `05_Frontend/src/globalStats.json` | 前端统计快照 | 和后端快照一起检查，避免仅检查数据库 |
| `users`、`sessions` | 账号、密码摘要、会话凭据摘要 | 排除，演示环境用独立账号 |
| `sources`、`revisions` | 正式资料和历史版本 | 按需分享经过筛选的当前版本，历史版本含操作者信息 |
| 候选正文、审核事件、任务记录和配置 | 可能包含原文、个人信息、内部标识或错误详情 | 默认留在本地 |

**推荐交付方式**

1. 团队复现基础版本时，提交源码、依赖锁和允许分享的资料包，接收方在空库运行 `scripts/import_seed.py`。无需共享 MySQL 数据目录。
2. 若要分享本机新增的资料，先按资料 ID、发布状态和授权范围筛选 `sources.body`，检查嵌套字段，去除账号、联系方式、私有 URL、模型原始返回和无权再分发的内容。保留来源、日期、单位、统计口径及审核状态。整理成与 `sources.json` 一致的 JSON 数组，在隔离空库验证后再合并。相同 ID 的修订需要单独处理，增量导入会跳过已有 ID。
3. 若必须完整迁移，使用独立受控渠道交接加密备份，保留在仓库以外。不要把 MySQL 数据目录、完整 SQL 转储、登录令牌、API Key 或本机环境配置放进 Git 历史。公开来源不代表可以任意转载，许可不清的内容仅提供原站链接与采集方法。
4. 核对 [统计数据来源与口径](04_Backend/data/STATISTICS.md)。`GET /api/sources` 当前可以匿名读取，发布服务前应单独审查可访问范围。

在终端 A 已配置数据库变量且 API 未运行时，可执行以下只读核对，查看当前库有多少条行业资料超出种子包。仅打印数量，不导出正文。

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import json,pathlib; from app.database import engine,sources; from app.scope import in_scope; from sqlalchemy import select; seed={r['id'] for r in json.loads(pathlib.Path('data/sources.json').read_text(encoding='utf-8-sig')) if in_scope(r)}; conn=engine().connect(); ids={i for i,b in conn.execute(select(sources.c.id,sources.c.body)) if in_scope(json.loads(b))}; conn.close(); print(dict(database=len(ids),seed=len(seed),only_in_database=len(ids-seed),missing_seed=len(seed-ids)))"
```

上述命令按 ID 比较，无法识别同 ID 的内容修订。若从未初始化，请先完成建库和导入。

## 常用接口

除公开读取接口外，按角色使用登录返回的 `Authorization: Bearer <token>`。参数和返回结构以当前服务的 `/docs` 为准。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/health`、`/api/sources` | 进程健康、资料分页 |
| POST | `/api/auth/login`、`/api/auth/logout` | 登录、退出 |
| GET | `/api/auth/me`、`/api/model/status` | 当前用户、模型配置 |
| POST | `/api/qa` | 证据问答 |
| POST | `/api/decision/scan`、`/api/decision/scenario` | 市场扫描、情景计算 |
| POST | `/api/decision/research`、`/api/decision/collect` | 研究分析、采集任务 |
| POST | `/api/discovery/scan`、`/api/academic/review` | 官方采集、论文审核 |
| GET / POST | `/api/academic/reroute` | 预览、确认旧评分分流 |
| PUT | `/api/sources/{source_id}` | 带版本校验的资料更新 |
| GET | `/api/sources/{source_id}/versions` | 版本追溯 |

## 测试与排错

在仓库根目录运行。后端测试使用临时 SQLite，默认关闭真实模型调用。前端构建使用当前 Vite 环境变量。

```powershell
Push-Location .\04_Backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location .\05_Frontend
$env:VITE_USE_BACKEND = 'true'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api'
npm.cmd run build
Pop-Location
```

构建产物在 `05_Frontend/dist/`。生产发布时应使用实际 API 地址或同源反向代理，关闭演示账户创建，清理已有演示访问权限，并配置 HTTPS、访问控制、日志脱敏和备份。自动测试不能代替真实 MySQL、联网采集和付费模型联调。

| 现象 | 排查步骤 |
| --- | --- |
| 健康检查成功，但登录或资料读取失败 | 测试 `/api/sources`。检查启动终端是否有 `MYSQL_PASSWORD`、MySQL 服务是否运行、是否误设测试 URL |
| MySQL 1045 | 使用 `mysql -h localhost -u go_global -p go_global` 验证同一账号和主机，检查授权与密码，避免直接删库 |
| MySQL errno 28 或 HTTP 500 | 检查数据库临时目录所在磁盘的剩余空间。即使项目在 D 盘，临时文件仍可能在 C 盘 |
| 页面仍是演示模式、请求 404 或跨域失败 | 检查两个 `VITE_` 变量、末尾 `/api`、5173 端口，重启 Vite |
| 千问 401、只有初评结果 | 核对密钥与区域、变量优先级、模型权限。修复后重启服务并仅补审失败记录 |
| 模型评分、引句校验失败 | 在任务详情区分接口失败、缺少原文引句和低分转人工。抽查一篇的原摘要及失败阶段，避免反复整批计费 |
| 统计同步全部跳过 | 检查已选国家、年份、指标和已有记录。新增为零可能是同一批数据已存在 |
| 问答输出截断 | 缩小到一个国家、一个决策和少量指标，保留错误编号排查服务端日志 |

## 提交到 GitHub

提交前先确认当前分支和远端，检查文档、课件、前端静态资源、数据快照以及包内示例。根目录忽略规则不影响已经被 Git 跟踪的文件。以下为按目录暂存示例，先完成资料授权核对，再执行暂存。

```powershell
git status --short --branch
git branch --show-current
git add -- .gitignore README.md 04_Backend 05_Frontend
git diff --cached --stat
git diff --cached --name-only
git diff --cached --check
```

如需提交设计报告，请单独选择确认可分享的文件。若误暂存了文件，可用 `git restore --staged -- 文件路径` 取消暂存并保留本地副本。若密钥曾进入提交历史，应立即撤销和更换，并在发布前处理历史记录。

在自己的开发分支检查无误后，再提交并推送该分支，通过 Pull Request 合并。

```powershell
git commit -m "Document EV research platform and reproducible setup"
git push -u origin HEAD
```

## 延伸阅读

- [MySQL 运行与迁移](04_Backend/MYSQL.md) · [资料更新中心](04_Backend/UPDATE_CENTER.md)
- [统计与市场数据](04_Backend/MARKET_DATA.md) · [来源目录](04_Backend/SOURCE_CATALOG.md)
- [论文预筛](04_Backend/DISCOVERY_FILTER.md) · [本地排序](04_Backend/LOCAL_RANK.md)
- [提问预处理](04_Backend/QUERY_PREPROCESS.md) · [回答组织](04_Backend/ANSWER_SYNTHESIS.md)

部分子目录文档记录早期迭代。当前入口以 `05_Frontend/src/Portal.vue` 和后端接口定义为准。前后端集成工作由刘星宇（LXY）负责，项目协作记录见 `02_Meeting_Minutes/`。

### 泰国车型新车登记量

在智能问答的标准或探索模式输入「泰国 MG4 2025 年第一季度登记量」。支持 MG4、AION UT、BYD DOLPHIN（海豚）、BYD ATTO 1。指定一个公历年，可细分到某月或季度。未指定时间时显示最近有记录的月份。缺月不计算总数。登记量不能替代零售销量、供需缺口或地区数据。严格模式排除这份未人工复核的快照。

数据由 Thailand Department of Land Transport（泰国陆运厅）统计，采用 sunJirapath 的 [thai-auto-data 月表](https://github.com/sunJirapath/thai-auto-data/blob/main/summaries/model_monthly.csv)，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。项目筛选四个车型、统一名称、保留月度登记数并按查询期间求和。详见[整理说明](https://github.com/sunJirapath/thai-auto-data/blob/main/DATA_SOURCES.md)。本地快照保存原文件 SHA-256，未逐月核对官方原件。

在 04_Backend 运行 `python scripts/import_th_registrations.py` 更新本地 JSON，也可传入已下载的 model_monthly.csv 路径。更新前检查车型、月份、重复行与数量，缺少已有月份会中止。更新后检查版本差异和测试。数据随源码分发，未加入定时调度或 MySQL 审核队列。
