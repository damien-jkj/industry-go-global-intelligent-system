# 市场行情与趋势（2026-11-29）

本次补充 11 份市场指标资料、32 项观测值，总资料库由 50 条增至 61 条，覆盖六个国家。不是新增 32 份独立文档：同一资料下的年度值、份额和增速按指标组织。

## 已实现

- 业务工作台 → 市场看板：国家、行业联动的指标卡片，包括销量、渗透率、本地生产 / 进口来源占比、电商收入、线上零售占比与品类结构。
- 统计值、估算值、预测值在卡片上分别标识，每项保留期间、单位、近似程度、机构、原文链接和复核状态。
- 同一来源、同一指标、单位和数值类型，存在至少两个历史时期时才绘图；预测值不进入历史图，不补造年度或季度。
- 删除原有 Q1—Q4 合成示例柱状图。越南 B2C 收入、马来西亚企业电商收入、新加坡线上零售份额、泰国本地产车份额支持历史变化图。
- 指标作为 sources 记录的 observations 字段保存；复用现有 GET /api/sources、增量导入和版本审计流程。AI 问答获得同一资料记录；检索词补充趋势、增速、份额、渗透率。未新增模型供应商，也未证明模型逐句判断准确。
- 前端遍历所有资料页，解决第 51 条以后不显示的问题。后端模式失败时显示错误，不自动切换本地数据。

## 口径

IEA 的 electric cars 包含 BEV 与 PHEV；份额不等于进口需求。泰国 2025 电商数值在 ITA 原文中仍为预测，按预测保留。印尼 2023 基数为估算，2028 为预测。马来西亚 ICTEC 为企业电子交易收入（包含 B2B 等），不能与消费零售 GMV 排名比较。新加坡为月度零售占比估算，11 月购物节与 12 月有季节性。越南使用 WTO 表 2.2 的同口径序列，不与其他报告不同口径的 2025 年 320 亿美元拼接。

## 本地验证与已有数据库

重启后端后，管理员在“资料审核”点击“同步新增资料到数据库”，再刷新业务工作台。已有 50 条的库应新增 11 条；重复导入新增 0 条。保留旧资料版本和人工审核结果。全新数据库初始化包含全部 61 条。

这批指标是核验后随代码提供的资料快照，不是实时价格、报价或实时行情流。现有资料更新中心仍然是固定网址检查，不会从官方网站栏目自动发现新文档。observations 的结构化数值尚无管理端编辑表单，也没有从新原文自动抽取、校验并替换指标的流程；新快照 / 新期间应另建资料记录，不能只改摘要就认为数值已更新。新加坡电动车指标当前缺项，不以其他国家的值填充。

## 来源

- IEA: https://www.iea.org/reports/global-ev-outlook-2026/trends-in-electric-cars
- ITA 泰国: https://www.trade.gov/country-commercial-guides/thailand-ecommerce
- ITA 印尼: https://www.trade.gov/country-commercial-guides/indonesia-ecommerce
- ITA 菲律宾: https://www.trade.gov/country-commercial-guides/philippines-ecommerce
- WTO 越南，第 54 页表 2.2: https://www.wto.org/english/news_e/news_docs/S490.pdf
- DOSM 企业 ICTEC 2025: https://www.dosm.gov.my/uploads/release-content/file_20260701151045.pdf
- SingStat 2025 年 12 月，第 2 页: https://www.singstat.gov.sg/files/c7a2cc5c-2ece-47cc-b127-a590c14f1159.pdf

更新：官方栏目发现已接通，详见 UPDATE_CENTER.md；上述固定网址限制仅描述原有资料检查功能。新栏目采集尚不自动生成结构化市场指标。

