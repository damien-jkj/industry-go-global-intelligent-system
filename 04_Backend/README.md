# 当前运行存储：MySQL

请先阅读 [MySQL 配置与迁移](MYSQL.md)。下方为此前阶段说明，涉及 SQLite 的部分已被 MYSQL.md 取代。

# Evidence API · 第一阶段后端

在仓库根目录运行：

```powershell
python -m venv 04_Backend/.venv
04_Backend/.venv/Scripts/python.exe -m pip install -r 04_Backend/requirements.txt
cd 04_Backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

接口文档：http://127.0.0.1:8000/docs
测试：在 04_Backend 执行 `.venv/Scripts/python.exe -m pytest -q`。

## 已实现

- GET /api/health：服务状态，明确无模型。
- GET /api/sources：国家、行业、整理方式、关键词过滤和分页。
- GET /api/sources/{id}：来源详情或 404。
- POST /api/compliance/screen：产品条件校验、国家行业参考依据和资料缺项。
- POST /api/qa：显式 503，模型尚未配置，不能返回模板冒充 AI。

数据是此前官方网页的整理快照，核验日 2026-11-28；没有后台爬虫或实时更新。数据来自前端 sourceRecords.js 的本次导出，运行时由后端 JSON 加载；后续应以数据库和版本管理为唯一数据源。不能仅根据国家行业相同认定政策适用于具体产品。税率、优惠资格缺失返回 null，不填零。

## 前端资料接口模式

启动后端后，在 05_Frontend 执行：

```powershell
$env:VITE_USE_BACKEND = 'true'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api'
npm run dev
```

仅“官方信息与政策”切换为后端数据；失败明确展示，不能静默回退本地资料。默认仍为本地快照模式。合规筛查和登录尚未切换真实后端。

## 接下来

优先实现服务端账号/角色、持久化报告与任务、审核及版本记录，再接真实 RAG。当前接口为无需登录的只读资料与无状态筛查，不对公网部署；前端演示登录不构成服务端鉴权。不保存企业输入，也不调用模型。新增写接口前先实现鉴权、归属校验和审计。

## 决策扫描接口

三个接口都使用当前会话身份，企业用户、研究分析员和管理员均可使用。

- `POST /api/decision/scan`：`countries`（1—6 个支持国家）、`industry`、`include_pending`（默认 true）、`focus`（最多 200 字符）；返回 markets、sources、actions 与方法说明。只读数据库，不调用模型。
- `POST /api/decision/scenario`：country、product、period、geography、coverage、unit、非负有限数 demand / supply、same_basis=true；返回明确标记为 user_assumption 的数量差额，不入库。
- `POST /api/decision/analyze`：country、industry、include_pending、focus；按相同筛选构建扫描，再将命中的原始来源交给现有问答服务；只有此操作调用模型，返回分析与引用版本。模型失败返回现有的细分错误码。

结构化供需观测除 metric / period / value / unit / basis 外，必须显式提供 role=demand 或 supply，以及一致的 comparison_key、product、geography、coverage、quantity_basis=available_quantity，才能进行配对。相同组存在多个需求或供给记录时保持歧义，不自动选一个相减；预测和近似值不参与实际缺口配对。数据不足显示待补，不自动从论文摘要推造数值。


## 当前业务范围

根据中期指导，当前仅支持新能源汽车出海。六国市场、销量与趋势、消费需求、产业链、充电设施、政策准入和投资研究继续保留；不再提供跨境电商与综合市场作为独立行业入口。前后端行业参数统一限制为“新能源汽车”，学术定期计划读取时自动收敛旧行业配置。正式资料查询、候选审核和新增种子导入仅使用新能源汽车资料。已有其他行业资料及版本历史保留在数据库中，不删除，也不改标签冒充新能源汽车；旧版本运行中的任务需先停止，并重启后端及调度进程后使用新范围。


## 新能源汽车资料来源扩展

资料更新中心保留原有 IEA 报告、IEA 新闻、ITA 市场情报、SingStat，并增加泰国 BOI、EVAT、印尼 GAIKINDO、马来西亚 MIDA、新加坡 LTA、ERIA，共 10 个栏目。按政府部门、国际组织、行业协会、研究机构分类，可搜索、全选可采集来源并保存定期计划。BOI 当前返回网页校验页，标为仅原站浏览，不参加自动采集。EVAT 通过公开附件 API 发现统计 PDF；仅可解析文本的页面或 PDF 节选进入候选，不保证提取图片图表。

学术平台增加 Semantic Scholar 与 arXiv，共 4 个平台。可选环境变量 `SEMANTIC_SCHOLAR_API_KEY` 用于 Semantic Scholar；未配置时可以尝试公开访问，429 如实记录并停止本平台本轮请求，不自动高频重试。arXiv 按至少 3 秒间隔请求，仅使用元数据和摘要，保留预印本标识，不声称经过同行评审或取得全文。各平台继续按国家、行业、研究方向、年份过滤，使用 DOI、来源标识和题名去重，并沿用 AI 评分与人工复核流程。

重启 API 和独立调度进程、刷新网页后，新来源自动出现在资料更新中心；无需修改数据库结构。新增来源不会自动增加正式资料条数，需执行采集并完成准入审核。联网可用性见 `04_Backend/SOURCE_CATALOG.md`。
