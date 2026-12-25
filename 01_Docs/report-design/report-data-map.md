# 从企业输入到出海报告 · E2 数据映射

依据 [报告规格 v0.4](report-spec.md)、[竞品取舍](competitor-analysis/differentiation.md) 和中期系统设计 V2.2。复验基线为本地 3bff8d9 的初始资料包。以下分开标记目前接口能提供的内容和拟实现的报告行为。

**首轮要帮助出口业务负责人决定是否值得接洽渠道、报价前还缺什么。** 无当地客户也可用。先做中国企业向泰国出口全新纯电乘用整车，再以单独出口电池和切换印度尼西亚检验边界。电商寄递保留在旧规格，当前不作为独立场景。

## 1. 报告先给企业什么

下表是按现有接口对 2025 年数据的取值示例，未接入动态页面。统计对象含纯电及插电混动乘用车，不能直接当作某款纯电车的需求量。

| 市场 | 2024 年销量 | 2025 年销量 | 同比 | 占新车销量 | 保有量 | 占在用汽车 |
|---|---:|---:|---:|---:|---:|---:|
| 泰国 | 80,400 辆 | 138,000 辆 | +71.64% | 23% | 364,000 辆 | 2% |
| 印度尼西亚 | 49,150 辆 | 115,300 辆 | +134.59% | 15% | 185,800 辆 | 1% |

[销量](https://ourworldindata.org/grapher/electric-car-sales) · [新车占比](https://ourworldindata.org/grapher/electric-car-sales-share) · [保有量](https://ourworldindata.org/grapher/electric-car-stocks) · [在用占比](https://ourworldindata.org/grapher/share-car-stocks-electric)

**泰国整车首屏示例**

> 建议先接洽泰国渠道，暂缓承诺含税交付价。2025 年泰国电动乘用车销量达 13.8 万辆，同比增长 71.64%，占新车销量 23%。这个规模值得核对同价位车型的竞争情况，仍不足以估算进口车型能获得多少订单。
>
> 计划于 2027 年 1 月进口。当前资料范围内没有足以确认该车型进口税率和认证义务的政策依据。请先准备车型规格表，由进口业务负责人核对税费明细和办理周期，再决定是否出具到岸后的含税报价。

这只是当前缺证情形下的可交付部分。正式验收还需至少一项有原文支持、能改变该业务判断的适用条件或明确排除理由。不得把固定样例里的税率、旧促销价、政策或泰国渠道直接写入新报告。

## 2. 生成前与生成后分别收集什么

以下为拟议业务字段，示例见 [三组输入](../../04_Backend/tests/fixtures/report_cases.json)。合并 defaults 和单个 input 即得该场景，expected 仅用于测试。

| 时机 | 字段 | 取值与缺失行为 |
|---|---|---|
| 从决策实验室带入 | country、industry、market_year、review_mode | 取当前查看的单个市场和已执行的扫描范围，年度取年度研究页面。若筛选改动未重扫，先确认并重查。直接进入时选国家，行业固定新能源汽车，默认标准模式 |
| 企业必填 | dispatch_country、product、business、product_type | 发货地、具体商品、业务方式、商品类别。企业关注点 focus 只能预填文字。缺少时保留草稿并指出具体字段 |
| 整车条件必填 | powertrain、form、use | 动力类型、整车或散件、乘用或其他用途。独立电池隐藏这些题；商品变化清除旧答案及衍生结论 |
| 生成前可答未知 | import_month、manufacture_country、origin_document | 分别表示预计进口月、制造地、产地文件状态。未知不阻断市场初筛。不能用发货地代替制造地，持有文件不等于取得优惠资格 |
| 系统生成或查找 | as_of、国家税目、政策期间、准入条件、同类车型公开信息 | 保存资料检索时点。分析日期、统计年度、计划进口月不可混用。无需用户提供税号或自行判断协定。只有能区分候选时才追问车型特征 |
| 阅读后按需补充 | business_note、origin_document、buyer_ceiling、seller_floor、price_basis | 可只填一项。买方上限与卖方下限须同币种、单位、地点和费用范围才求差。未找到经销商时不询问报价。多项共用草稿，切换保留，一次提交一个新版本 |

## 3. 每一节从哪里取数

下表路径相对 /api。报告生成服务尚不存在。当前 Portal.vue 传入的 reportContext 为空，ReportWorkspace.vue 嵌入固定 HTML。D5 应复用其展示与交互设计，业务数据从以下路径取。

| 报告区块 | 现有来源和字段 | 进入正文的条件与缺口 |
|---|---|---|
| 范围与摘要 | POST decision/scan 的 countries、industry、focus、review_mode、generated_at | 新增企业事实快照。摘要引用正文结论及限制，说明建议、关键证据和下一步。不能把多个选中国家混作一份报告 |
| 市场规模与变化 | POST decision/research 的 year、fields、markets[].cells、history、growth | 请求显式传 year 和 review_mode。按指标名与单位查 fields，再按同一索引取值。检查 conflict、items 和基期；上年缺失或为零不算同比。百分数已经按百分单位返回 |
| 市场依据 | POST decision/scan 的 markets[].capacity、shares、trends、sources；GET sources/{id} 的 version 与 observations | 不能只取扫描首条或默认最新年。保有量从年度研究取。按 items[].id 连接 sources[id]，核对国家、版本、年份、单位、原值。若资料更新或卡片缺失，重取一致快照或暂缓该条 |
| 产业链及供需 | 扫描的 structure、signals、gaps、limitations | 关键词命中仅作线索。无同商品、同口径供需量则不报缺口；企业试算另标假设。电池出口时整车销量只作行业背景 |
| 竞品、渠道与价格 | POST compliance/screen 的 retail_references，限一般贸易纯电乘用整车的标准和探索模式 | 按 market、currency、price_type 分开展示。offers 中 price_date 保留官网时间精度，observed_on 为收录日期。保留配置、质保出处、condition、url、version。只作历史参考，不用于采购试算、进口计税或最低价排序。无截止日不能推断促销持续到计划月份 |
| 政策影响 | GET sources/{id} 的 publisher、url、location、published、period、scope、reviewStatus、policyState | D4 补结构化起止、适用主体、产品、措施、条款、版本及替代关系。按进口月核对，跨月变动时追问日期。历史窗口只用于解释排除；产业补贴、进口优惠和强制义务分列 |
| 关税、认证与登记 | POST compliance/screen 接收 country、industry、product、product_type、business、import_month、origin_document 和 review_mode | 按商品和月份展示 matched、excluded 与 gaps。证据按 source_id 关联 evidence。product_match_verified 为假时不确认车型适用。关税和资格为空时不参与报价 |
| 进口办理参考 | 商品初筛的 process_guides，限标准模式一般贸易出口 | 仅放在准备材料章节，保留 note、source_id、version、url、page_sha256 及复核状态。reference_only 表示只有办理参考。不得据此确认税率、许可、优惠资格或补齐缺失的政策证据 |
| 行动和版本 | 扫描 actions 可提示市场缺项。资料版本可在 sources[id].version 取得 | D5 新增负责人角色、交付件、继续或暂停条件。按用户隔离版本，固化输入、结论、证据节选与变更摘要；历史版本不得依赖最新原文重新拼接 |

### 证据和版本的约束

- 每条判断至少保留结论编号、状态、所依赖输入、来源 ID 与版本、国家、定位、链接、期间、审核依据和计算过程。来源卡片缺字段时由后端按相同权限补齐；不把未核验摘要同时带入规则准入的统计结论。
- 延用规格的已核验、待核验、未取得资料、来源冲突、不适用五种判断状态。审核状态独立保存。只有明确排除条件才标不适用。无法证明条件不满足时列出缺项。来源冲突时并列差异，不能取平均税率。
- 标准模式只采用可准入事实；严格模式缺证时不给探索结果；探索模式待审内容单列为线索。引用外部摘要不能证明法律义务。模型关闭时用结构化数据和规则生成能验证的章节。
- 联合来源必须在同一业务范围内。若年度研究与扫描两次请求读到了不同版本，D5 后端须在同一数据快照重算。报价补充只重算价格和行动；产地文件变化重查优惠条件。换国家或商品另开报告，清除不再适用的条目，旧版本保持可读。

## 4. 验收样例与完成边界

| 编号 | 操作 | 通过条件 | 负责环节 |
|---|---|---|---|
| TH-CAR | 中国出口全新纯电乘用整车到泰国，不填税号、原产文件或客户 | 销量 138,000 辆，引用 OWID-EV-THA-2025 及其版本。给出决策和政策条件，未知税率不作零。缺整车或散件答案时先补问 | E3、D4、D5，RPT-01/05/07 |
| TH-BAT | 在相同目的国选择单独出口动力电池 | 排除整车专属规则，保留排除依据。不得把 138,000 辆写成电池销量，不能继承整车报价 | E3、D5，RPT-03/08 |
| ID-CAR | 泰国报告改选印度尼西亚 | 年度销量切换为 115,300 辆，引用 OWID-EV-IDN-2025。页面、下载件及新版本不得出现泰国政策、价格或来源 | D5、E4，RPT-04 |
| UPDATE | 同一草稿补产地文件和采购价，先仅填买方上限，再补同口径卖方下限 | 保留草稿，首轮不算差。一次提交版本加一，明确变更与不变项，确认文件不自动授予优惠 | D5、E4，RPT-06 |
| GUARD | 严格模式缺证、旧政策与新规冲突、模型关闭、跨账号访问 | 不自动扩大范围或补造数字。保留可支持章节。其他账号不得读取报告或下载件 | E3、D5、E4，RPT-02 的时间判定逻辑迁移至整车 |

**已自动检查的范围**为企业账户访问上游接口、两国年度值与来源版本、换国后扫描引用隔离、严格模式边界及现有筛查的有限结论。运行 `04_Backend` 下的 `.venv/bin/python -m pytest -qs tests/test_report_inputs.py`。上述商品排除、版本回看、导出、账号隔离和动态报告仍需在对应环节实测。

竞品取舍对应三条验收线索。沿用 GTH 样本中六位编码与国家细目可能错配的观察，TH-BAT 检查能否排除不对应商品。沿用 Trade Map 的分指标比较思路，TH-CAR 保留可复算口径。沿用 ROSA 的条件追问思路，UPDATE 区分材料事实与资格结论。具体依据见[原调研](competitor-analysis/differentiation.md)。
