# 远航 · 新能源汽车出海智能服务系统

远航聚焦全球纯电乘用车进口需求，帮助企业筛选优先调研市场、复核证据并形成可追溯的研究报告。

当前版本面向本地开发与课程演示。全球纯电乘用车进口快照覆盖 **156 个市场**，补充资料目录独立维护，各国的统计年份和指标覆盖度不同。系统只处理新能源汽车业务，历史库中的其他行业记录保留原标签。

[快速启动](#快速启动) · [模型配置](#模型配置) · [数据库与数据发布](#数据库与数据发布) · [测试与排错](#测试与排错) · [提交到-github](#提交到-github)

整合分支的功能、依赖更新与验收路径见[整合与交接说明](01_Docs/INTEGRATION.md)。组员首次运行推荐按[本机启动说明](04_Backend/TEAM_DEMO.md)使用 **AI 模式**。启动命令已包含 `--build --ai`，请使用自己的 DeepSeek API Key，调用可能计费。演示库退出后清空，长期保存研究结果请使用 MySQL。

## 答辩速览

**远航帮助中国纯电乘用车企业回答一个具体问题：下一步先调研哪些海外市场，为什么？** 系统以 UN Comtrade 的 HS 870380 进口金额为主线，把企业筛选条件、市场排名、数据可信程度和研究报告串在一起。进口额反映跨境采购规模，无法单独证明当地零售需求、品牌竞争力或投资收益。

### 企业主业务流程

首页输入调研需求 → 在市场机会评估核对条件 → 比较候选与预测 → 可选 AI 解读 → 生成报告 → 保存版本或导出 Word、PDF。也可从全球市场洞察带入地图筛选条件。地图的搜索词和趋势对比篮只用于浏览，不限制排名。管理员补采属于支持流程，企业用户无需等待采集或配置模型即可完成一次研究。

### 演示路径

1. **全球市场洞察**　从 2025 年全球进口地图出发，点击市场核对年度金额、月度走势和主要供货来源。中国来源指进口伙伴，不能直接解释为中国品牌份额。
2. **市场机会评估**　保留全球、均衡、最低进口额 1,000 万美元、前五名。观察首选市场，再切换规模或成长偏好。对比名次、质量分和散点图，解释为什么需要核查小基数高增速市场。
3. **实验预测与历史检验**　切回默认条件，展开市场预测 V2，切换市场查看前三项 SHAP 贡献。点击运行历史检验，比较综合评价和简单基线。
4. **研究报告**　点击生成研究报告，检查筛选条件、数据版本及预测边界，保存版本后导出 Word 或预览并下载 PDF。无需模型密钥即可走通。已配置模型时可另选“让 AI 解读排名”，询问“若只调研两个市场，应如何取舍？请指出最需核验的数据。”
5. **智能体协作**　管理员查看待补采表及最近记录。演示时查看计划即可，执行补采需要网络，新增记录会改变数据版本。

### 三个智能体如何协作

| 角色 | 如何处理 | 交付给下一步 |
|---|---|---|
| 市场决策 Agent | 依据地区、规模、方向与偏好筛选，识别仅缺一项就能参评的市场 | 候选市场、缺口优先级、复评条件 |
| 数据采集 Agent | 按期间和伙伴请求联合国公开表，跳过近期无新增的重复任务 | 原始记录、请求范围、未报市场 |
| 数据质量 Agent | 核对 HS、流向、金额、重复项、中国来源和年月一致性 | 合格新增值、拦截原因及剩余缺口 |

复评沿用原始条件，记录补采前后的可比市场数与缺口数。自动模式由前端逐轮调度，可选 2、3、5 张表。可比市场增加、连续两轮无新增、接口异常或达到预算时停止。离页或点停止取消后续请求，已发送的本轮可能执行完毕。三个角色由规则、算法和接口协作实现，不要求三个独立大模型。大模型在配置后负责需求解析、工具选择和研判解读，数值排名由本地算法计算。

### 核心算法与证据

- **数据范围**　随附快照共 6,839 条贸易记录，156 个目的地市场。2017–2025 年为年度窗口，2023 年至 2026 年 11 月有部分月度数据，其中 2026 年 11 月仅 1 个市场。2025 年默认条件下 85 个市场可比，要求完整来源结构时为 35 个。缺报不补零。
- **调研优先级**　连续四年正进口额、近两年有效中国来源额是基本条件。进口规模、三年增长、中国来源占比、占比变化及增长稳定性经缩尾后进入熵权 TOPSIS，可选来源集中度 HHI。用五种偏好测名次变化，结合 Pareto 前沿、K-Means 聚类识别市场差异。
- **数据质量**　年度金额 20、中国来源 15、月度覆盖 25、年月一致 15、来源结构 15、有效数量 10。质量满分 100，独立于机会得分。缺项会降低可核查程度，并不意味着已报数值错误。
- **历史检验**　以次年进口额增量前五为目标。默认全球条件下用 2020–2024 年分别排序，对照 2021–2025 年结果，五轮平均命中率为规模排序 52%、等权 TOPSIS 16%、熵权 TOPSIS 4%、规模与偏好名次融合 48%。这些结果支持保留规模基线。当前综合得分用于多目标调研排序，不作为增长概率。
- **年度预测 V1**　基于 319 条带标签市场年度样本和 12 个特征，训练集 98、滚动验证 143、独立测试 78。验证选出 LightGBM，另有 XGBoost 与岭回归对照。仅看 2025 年测试，LightGBM 与规模排序均命中 2/5，NDCG@5 分别为 0.382 和 0.509。单年试验和上面的五轮回测口径不同。历史快照可能包含事后修订。
- **本地模型 V2**　2025 年评估中展开“市场预测”，切换全球进口增量、增速（2026 年 7 月至 2027 年 6 月，56 个市场）和中国来源进口增量（2026 全年，85 个市场）。前两项共享 2,034 个重叠窗口，第三项使用 319 个年度样本。每项独立训练 LightGBM、XGBoost、CatBoost 与 LambdaRank。三种回归值取均值，四模型名次百分位取均值。SHAP 只解释 LightGBM。单期留出检验前五命中率依次为 40%、80%、60%，中国来源任务低于动量基线的 80%。不替换正式排名。
- **运行方式**　后端读取 04_Backend/data/trade_v2.json，快照不匹配时隐藏。生成研究报告时附带预测。AI 工具选择 forecast 时传入情景。重算时用已安装训练依赖的 Python 执行 `python 04_Backend/scripts/predict_v2.py ./EV_V2`，需要该目录下的 dataset 与 ev_v2_results。脚本加载 12 个本地模型并核对训练导出值。V1 年度实验保留作历史对照。

### 后续实验（尚未上线）

后续增加独立测试窗口，探索宏观变量和 GPU 调参。按时间滚动检验并保留简单基线，未验证的目标不写成实际成绩。更新历史 V1 实验时，可用 04_Backend/scripts/export_annual_experiment.py 读取解压后的 ev_results 目录，检查模型、特征、快照与测试结果后，将 UTF-8 JSON 输出更新至 05_Frontend/src/annualExperiment.json 并重新构建。

## 功能与权限

| 入口 | 主要用途 | 使用角色 |
| --- | --- | --- |
| 首页 | 进入市场研究、问答和报告工作区 | 全部 |
| 全球市场洞察 | 全球进口地图、月度热力图、来源结构、多市场品牌和车型对比 | 全部 |
| 市场机会评估 | 多指标排名、敏感性、聚类与规模增长四象限 | 全部 |
| 商品准入 | 按目标市场、商品及进口时间筛查，查看适用条件，编制单国报告 | 全部 |
| AI 研究助手 | 自动区分国别资料、进口额、市场推荐和多市场品牌数据。未配置模型时仍可查资料、算排名 | 全部 |
| 我的研究报告 | 市场评估和国别简报可编辑并导出 Word、PDF。单国准入报告可补充条件生成新版。两类记录均按账号保存 | 全部 |
| 智能体协作 | 查看缺口、补采、核验和复评记录 | 管理员 |
| 数据中心 | 按地区和年份核对贸易数据覆盖 | 管理员 |
| 数据质量与审核 | 资料复核、指标维护，管理员另可查看论文审核评测 | 研究分析员、管理员 |
| 数据采集任务 | 发现官方资料、检索论文、同步统计数据、运行审核和跟踪任务 | 管理员 |
| 账号与角色 | 查看角色相关信息，具体操作能力以服务端接口为准 | 管理员 |

**示例任务**　在全球市场洞察选中印度尼西亚，点击“查看印度尼西亚国别分析”，核对统计年度，选择“整理印度尼西亚市场简报”即可编辑并保存。也可在国别分析中点击“核查印度尼西亚商品准入”，筛查后编制准入报告。对于只覆盖贸易数据的市场，系统保留进口查询，不提供其他国家的准入结论。

**数据口径**　评估基于进口额，国别分析使用年度指标，品牌和车型分析按来源区分注册量与销量。各类指标不能直接相加。标准模式可引用通过规则核验的年度数据、人工复核资料及 AI 审核通过的学术摘要。严格模式只查人工复核资料，探索模式允许查看待核验内容。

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
| `05_Frontend/src/main.js`、`Portal.vue`、`api.js` | Vue 入口、角色导航、Axios 和内存会话 |
| `05_Frontend/src/DecisionLab.vue`、`EvidenceQA.vue`、`UpdateCenter.vue` | 决策分析、对话及资料更新页面 |

## 快速启动

**组员演示（推荐）**　按 [Windows 和 macOS / Linux 启动步骤](04_Backend/TEAM_DEMO.md)配置环境，使用 `--ai` 启动，在浏览器打开 [本机演示页](http://127.0.0.1:8174/)。免费本地模式只需去掉 `--ai`。

**长期开发（MySQL）**　以下以 Windows PowerShell 为例，从仓库根目录开始。用两个终端分别运行后端和前端。推荐在终端 A 输入个人 DeepSeek 密钥，调用按个人账户计费。留空则关闭模型。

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
Remove-Item Env:QA_DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
$env:LLM_BASE_URL = 'https://api.deepseek.com'
$env:LLM_MODEL = 'deepseek-flash'
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host '个人 DeepSeek Key（推荐，留空关闭模型）' -AsSecureString)).Password
$env:LLM_ENABLED = if ([string]::IsNullOrWhiteSpace($env:DEEPSEEK_API_KEY)) { '0' } else { '1' }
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
- 第二条实际读取数据库，返回当前行业的资料总数。登录后打开全球市场洞察，选择市场并执行扫描。
- [交互接口文档](http://127.0.0.1:8000/docs) 可查看请求结构。登录后请求 `GET /api/model/status` 查看模型配置，实际可用性仍需用一条真实请求验证。
- 同一标签页刷新后会恢复会话并请求服务端核验。会话过期或点击侧栏底部退出图标后需重新登录。浏览器禁用会话存储时仅在内存中保留登录状态。

## 模型配置

按上面的 MySQL 步骤输入个人密钥后即可使用普通问答、市场排名解读和 AI 报告撰写。需要更换密钥时，停止 Uvicorn，在终端 A 重新执行第 2 步的环境配置与启动命令。

如果只开放普通问答，可改用 `LLM_ENABLED=0` 和单独的 `QA_DEEPSEEK_API_KEY`。此时市场推荐只显示本地排名，无法使用 AI 报告撰写。仅设置问答密钥不会启用完整 AI 模式。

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

### 全球纯电乘用车进口需求

全球市场洞察默认展示 UN Comtrade 年度 HS 870380 进口金额。以目标市场为报告方，伙伴 0 为世界、156 为中国，使用当年美元 primaryValue。中国内地不参与目的地排名。2017–2025 年历史快照覆盖 156 个市场，每年覆盖不同。缺报、分母为零或中国来源额大于总额时不计算占比。进口金额不能直接代表最终消费、车辆数量或品牌销量。

按进口增量筛选，再比较中国来源占比的百分点变化。可同时勾选五个市场。六年连续记录可用于下一年基线估算，以最后三年逐年回测的 WAPE 在上年值和三年均值间选择。回测用于选模，不代表独立测试精度。智能问答选择“全球进口数据”可在浏览器本地计算。新增快照独立于 MySQL。

在 04_Backend 中执行 `.\.venv\Scripts\python.exe scripts\global_imports.py --refresh` 下载 [UN Comtrade](https://comtradeplus.un.org/) 和 [Natural Earth](https://www.naturalearthdata.com/) 数据。成功后重新构建前端。原始缓存放在 data/private，外部分发快照前核对供应方授权。

### 智能体协作与补采

管理员在「市场机会评估」执行研究后，点击「检查缺口并补采」。也可从「资料管理 → 智能体协作」进入。缺口统计按所选地区、近四年全球进口额、近两年中国来源进口额及有年度记录的当年月度进口额计算。缺口数包含未通过规模门槛的市场，不能当作可比市场数。

每次点击「补采并复评」只请求一张 UN Comtrade 公开表。优先检查只差一项年度记录的市场，同版同范围近一天无新增的表后排。报告方编号见 data/trade_reporters.json。新值按基础快照版本写入 trade_repairs，原始值不覆盖。更换基础快照后需重新核查，预测文件也必须匹配当前版本。任务结果保存在 agent_repair_runs，显示最近 30 次。

该流程按规则调度，不调用付费模型。建议单进程运行，进程内锁不提供跨实例互斥。接口超时后刷新任务记录再决定是否重试。来源缺报时保留空值。

### 全球纯电乘用车进口研究

在全球市场洞察筛选地区、年份、进口门槛和变化方向后，可把这些条件传到市场机会评估。地图搜索框只用于定位市场。评估默认使用本地算法，勾选模型解析才调用 API。选择「让 AI 解读排名」并确认发送后，助手锁定本次条件和数据版本，调用模型选择月度、来源或历史预测工具，再对本地计算结果请求思考模式解读。模型不可用时仍能生成纯量化报告。

研究助手的进度由当前后端进程暂存，多进程部署时可能看不到全部阶段。报告要点击保存才会写入 market_notebooks，每次保存新增一版。正文和图表数据由用户编辑或确认，不能当作不可篡改的审计记录。Word 导出以表述和金额明细为主，保留图形请用浏览器打印为 PDF。

当前 UN Comtrade 快照含 HS 870380 年度进口数据（2017–2025）、月度数据（2023 至 2026 年 11 月，部分缺报）和 2025 年来源分布，共 6,839 条。各市场覆盖不同。进口额为美元，不能当作终端销量。仅单位为件、未标为估算且数量为正整数时展示单车进口均值，不能当作零售价。

默认比较最近四年进口额连续为正、有连续两年中国来源数据且当年进口额至少 1,000 万美元的市场。用熵权 TOPSIS 综合比较，样本足够时对两端各约 5% 的极值缩尾。名次区间取五种偏好下的最好和最差名次。限定来源竞争分析会缩小样本，排名仅适用于本轮筛选。

管理员点击「同步快照到数据库」或在已配置数据库的 04_Backend 目录运行以下命令。未同步时详情与优选读取本地快照，重复导入同版本不会新增记录。年度地图使用前端打包的快照，更新后需重新构建。

```powershell
.\.venv\Scripts\python.exe scripts/import_trade.py
```

重新采集时依次运行 scripts/global_imports.py --refresh、scripts/trade_detail.py --fetch，后者复用已有缓存。再使用安装了 NumPy 的 Python 运行 scripts/train_trade.py，或把 data/trade_detail.json 上传为 Kaggle 输入并运行 scripts/trade_forecast.ipynb。预测与快照版本不符时不展示。

历史实验用 2025 年上半年选择上月值、上年同月值、三月均值或跨市场岭回归，下半年滚动检验。WAPE 为绝对误差之和除以实际进口额之和。72 个市场中 28 个优于上月值基线。2026 年 1 月为历史预测时点，不代表最新行情。

### 品牌与车型研究

点击“全球品牌与车型”，可查看各市场已披露的品牌、车型和欧洲历史档案。另可查看马来西亚 JPJ 月度注册和英国 DfT 年度首次注册。选择品牌可筛选车型并导出 CSV。点击“返回进口地图”可继续查看贸易数据。

- [马来西亚 JPJ](https://data.gov.my/data-catalogue/registration_transactions_car)（CC BY 4.0）按注册月、品牌及车型汇总 electric，并逐月核对 [JPJ 动力类型总表](https://storage.data.gov.my/transportation/registrations_type_fuel.csv)。数据从 2004 年起，早期明细与总表的分母有差异。两张表来自同一机构。
- [英国交通部 DfT](https://www.gov.uk/government/statistical-data-sets/vehicle-licensing-statistics-data-files) 使用 VEH0270 的 Cars 和 BATTERY ELECTRIC，按 Make、GenModel 汇总。包含英国公共部门信息，依照 [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) 提供。后续发布如更换下载链接，更新脚本 UK 常量。
- 纯电注册占比的分母为同一表内全部动力注册。品牌份额的分母为纯电注册。HHI 使用未舍入百分比的平方和。增长按上年同期计算。最近 12 个月逐月向前回测三种基线，WAPE 为绝对误差总和除以实际量总和，选取误差最小的基线预测下一月，仅作参考。

在 04_Backend 中执行以下 PowerShell 命令刷新。DuckDB 只用于离线处理。去掉 --refresh 可复用 data/private 中的本地文件。校验失败时保留原快照，成功后前端需要重新构建发布。

~~~powershell
.\.venv\Scripts\python.exe -m pip install duckdb
.\.venv\Scripts\python.exe scripts\registration_market.py --refresh --through 2026
node --test ..\05_Frontend\tests\registrations.test.js
~~~

### 统计与市场分析

1. 用管理员账号打开资料更新中心，在统计采集区域选择市场并检查缺项。首次演示先用本地校验。使用本地充电点表时选中对应同步选项，确认 `04_Backend/data/iea_ev.csv` 存在。
2. 系统按市场、年份和指标检查已有值。OWID 提供销量、保有量和占比等序列，马来西亚 JPJ 提供注册数据，UN Comtrade 快照提供 HS 870380 进口额。双模型校验跳过本地文件和快照。
3. 在全球市场洞察比较同一年度的进口金额。点击「全球品牌与车型」查看英国或马来西亚数据，注册量与进口额分开解读。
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

### 问答与报告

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

- [MySQL 运行与迁移](04_Backend/MYSQL.md) · [数据采集任务](04_Backend/UPDATE_CENTER.md)
- [统计与市场数据](04_Backend/MARKET_DATA.md) · [来源目录](04_Backend/SOURCE_CATALOG.md)
- [论文预筛](04_Backend/DISCOVERY_FILTER.md) · [本地排序](04_Backend/LOCAL_RANK.md)
- [提问预处理](04_Backend/QUERY_PREPROCESS.md) · [回答组织](04_Backend/ANSWER_SYNTHESIS.md)

部分子目录文档记录早期迭代。当前入口以 `05_Frontend/src/Portal.vue` 和后端接口定义为准。前后端集成工作由刘星宇（LXY）负责，项目协作记录见 `02_Meeting_Minutes/`。
