# 远航后端

- [独立复验与演示](REPRODUCE.md)使用临时 MySQL。持续运行请按[项目说明](../README.md)配置数据库、服务端账号和前端地址，迁移参见 [MySQL 说明](MYSQL.md)。
- 启动后打开 http://127.0.0.1:8000/docs 查看接口。后端模式通过登录会话控制业务访问，管理接口另查角色。请勿将本机演示账号暴露到公网。
- 资料库由初始资料、同步快照和后续审核记录组成。商品筛查按市场、商品、业务和证据范围返回匹配与排除依据。实际税率与优惠资格无依据时为 `null`。
- `POST /api/reports` 保存用户输入和当次报告快照，换账号不能读取其他账号的报告。同一演示账号共享历史，请勿填写真实机密数据。浏览器内的区域价值成分试算金额不提交。
- 报告的规则计算可在模型关闭时运行。智能问答、论文评分与评测有独立的配置和证据要求。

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
