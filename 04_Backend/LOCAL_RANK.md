# 远航采集与本地排序

## 人工训练
在 04_Backend 中复制 data/labels.template.jsonl 为 data/labels.jsonl，每行一篇。把 null 换成整数 1（从题名判断值得优先研究的海外销售、消费、准入或投资证据）或 0（如单纯电池结构设计）。不确定的行先从训练副本移除。原模板来自已入库资料，需另补未入库、无关及容易误判的真实题名。避免把同一论文的多个译名分入两组。

    .\.venv\Scripts\python.exe -m app.local_rank data/labels.jsonl

至少每类 5 条才能运行，建议每类 100 条以上。每类固定留出约 20%，holdoutCorrectTotal 是各类的 [正确数, 总数]。训练会替换 data/paper_rank.json，备份已有权重后再执行。重启后在论文检索中按相关性排序，勾选本地题名排序。仅对各页重排，不改变审核和发布条件。比较同一组检索词前 20 条的人工相关率、重复率及新国家覆盖率后再决定是否长期使用。

默认实验权重用旧版模型相关性 ≥20/25 作为弱标签。108 篇训练、27 篇留出，低优先级 11/17，高优先级 4/10，不宜默认启用。

## 官方统计
决策实验室选择国家后扫描，在统计采集中关闭双模型验证并同步。data/comtrade 保存 UN Comtrade 2017–2025 年 HS 870380 对全球进口金额快照，原始查询见 app/extra_feeds.py。缺报不填零。重复同步跳过相同值，冲突提示核对。快照不自动更新。

从 https://www.iea.org/data-and-statistics/data-product/global-ev-outlook-2026 下载国家数据，整理为 UTF-8 data/iea_ev.csv，再勾选 IEA。列名 region,category,parameter,unit,year,powertrain,value。只读 Historical、EV charging points、charging points，动力类型使用 Publicly available fast 和 Publicly available slow 成对合计，或 Publicly available total。首列用英文国家名，需逐国检查映射。无可识别数据不会写入。

## 双模型
沿用 TRUST_V5=1 开关启用新版双审。首轮建议仅 1 篇。若千问失败，保持候选状态并保存有效初评，勾选仅补审失败记录后重试。旧版只有错误类型的记录需要重新初评。不要在未确认接口恢复前批量重试。
