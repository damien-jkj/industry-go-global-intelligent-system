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
