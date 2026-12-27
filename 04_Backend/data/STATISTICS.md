# 年度数据来源

- [IEA Global EV Outlook 2026](https://www.iea.org/reports/global-ev-outlook-2026)，CC BY 4.0。经 [OWID 整理](https://catalog.ourworldindata.org/garden/iea/2026-06-18/ev_charging_points/ev_charging_points.parquet) 的充电点原表保存为 ev_charging_points.parquet。iea_ev.csv 取系统支持国家的 public_charging_points，剔除缺值和地区合计，有快慢分项时核对相加结果。2010–2025 年，42 个市场，437 个值。统计口径为公共充电点，不可当作充电站数。
- [UN Comtrade](https://comtradeplus.un.org/) 的 comtrade/*.json 保存 2017–2025 年 HS 870380 进口额，全球伙伴，当年美元，查询参数见 app/extra_feeds.py。快照不是实时数据。
- 缺项补采只请求选定年份尚缺的国家与指标。无来源的市场保持空白，冲突不覆盖。新增记录待人工复核。

## 两国报告快照同步

在配置好项目数据库并完成初始导入后，从后端目录运行 `python scripts/sync_report_snapshots.py` 预览泰国、印尼 2025 年公共充电点和 HS 870380 进口额。加 `--apply` 按指标追加缺失年度记录。相同值跳过，异值保留原记录并输出冲突。两个指标分别提交，中断后可重跑。

标准模式仅自动使用与 app/snapshot_evidence.py 指定文件版本、来源、口径和原值完全一致的单年度初始记录。已存在的跨年记录不会自动获得该资格。更新原表后需重新核对文件与测试样例。校验不能证明数据仍是最新版本，也不会改变人工复核状态。

## 商品筛查的办理参考

`process_guides.json` 只列出已逐项对照过的四个官方指引版本，供商品筛查使用。它不改变统计准入规则、资料审核状态或问答检索范围。泰国税务局的进口增值税税基说明及印尼海关的登记、估价、申报指引仅用于准备工作。严格模式不返回此项，探索模式使用原线索。

- `record_sha256` 由 app/process_guides.py 的 fingerprint 对含版本的完整记录和展示说明计算。修改来源、原文摘要或说明后自动停用旧参考。
- `page_sha256` 针对 app/refresh_service.py 的 fetch_text 返回的规范化正文 UTF-8 字节。2026-12-25 首次收录时已与官方页面比对。每次筛查读取已保存的监测状态，不实时抓站。若没有后续检查，只能说明该日收录版本。
- 在资料更新中心检查来源。首次检查与已收录正文不同会建立候选，跳过模型提取。最新检查失败、正文变化或有不同的待处理快照时隐藏该参考。整页指纹变化也可能来自页面排版或导航变化。复查对应条文和展示说明后才可更新指纹，切勿直接接受新页面。人工复核记录走原审核流程。

## 乘用车价格快照

`retail.json` 是独立的品牌零售价参考，不参与市场统计、政策准入或问答。首批来自 [MG Thailand](https://www.mgcars.com/th/cars/mg4-my2026)、[GAC Thailand](https://www.gacgroup.com/th-th/hatchback/aion-ut) 和 [BYD Indonesia](https://www.byd.com/id/pricelist)。DOLPHIN 的[历史质保说明](https://www.byd.com/id/newsroom/berpetualang-bersama-byd--garansi-purnajual-diberikan-untuk-kete)仅适用于所列车型。质保为空表示未收录。

从后端目录手动运行 `python scripts/check_retail.py`。只读核对固定页面中的收录配置和价格、雅加达 OTR 地区及报价日期、AION UT 的特别价条件。页面结构变化、冲突或请求失败会以非零状态退出。脚本不检查库存、质保变更、其他促销或报价有效性，不自动覆写快照。复核变化时应更新对应页面的 version、observed_on 与 offers，并同步调整测试。旧报告需保留当时的完整快照。

价格均为原币每辆，未做汇率换算。截止日期明确且已过期的活动会被跳过。无截止日期的特别价仅表示官网在收录日展示该金额。价格引用使用独立的 id 和 version，不能用这些 id 请求政策原文接口。
