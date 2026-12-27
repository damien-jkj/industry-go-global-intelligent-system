# 两国整车关税资料更新

管理员打开「资料更新中心 → 关税数据」。当前覆盖泰国、印度尼西亚进口中国全新纯电乘用整车的两个候选税号 87038097、87038098。历史表对照单独存储，不能替代实际计税日期的核验。

## 资料与版本

| 来源 | 定位 | 提取值（97 / 98） | 使用边界 |
|---|---|---|---|
| [泰国一般表](https://thaitr.dft.go.th/storage/measure_info/385E5JkByOlpebXTRI7Sl238lJJI7ZIVlLRahzee.pdf#page=456) | PDF 456 | 80% / 80% | 读取减征后从价列，避免取到同一行的 200 |
| [泰国海关 ACFTA 附表](https://old-www.customs.go.th/data_files/70b31bc6bcfb5f69586d724cba929620.pdf#page=342) | PDF 342 | 0% / 0% | 仅识别原表明确免税且例外名单与本版相同的行。协定资格另核 |
| [印尼 PMK 26/2022](https://peraturan.bpk.go.id/Home/Download/209374/26_PMK.010_2022.pdf#page=617) | PDF 617 | 50% / 50% | 一般税表 |
| [印尼 PMK 46/2022](https://api.insw.go.id/assets/upload/intr/1649034282492.pdf#page=395) | PDF 395 | 50% / 50% | ACFTA 税表。INSW 与财政部文件同一哈希，只计一次 |
| [印尼投资部第 1/2024 号附件 IV](https://jdih-storage.bkpm.go.id/jdih/jdih/2024PermeninveshilBKPM001-.pdf#page=13) | PDF 13 | 50% / 50% | 独立核对 MFN 列，不取 PPnBM 列或散件行 |

2026-12-27 实测。每份原件的 SHA-256、读取时间、下载地址及两个提取值保存在[随包快照](data/tariff_observations.json)。五个文件共十个值，实际只有四组国家与待遇组合。表中日期为原法规年度，读取时间仅表示文件获取时间。初始资料与上述快照分表，统计 274 条初始资料时不叠加税号数量。

## 更新和复核

1. 运行项目的 `scripts/import_seed.py`，仅为没有成功记录的来源安装快照。组员临时演示也会载入。已运行的 API 和调度器需要重新启动才能加载本版代码。
2. 管理员点「检查来源」。系统只访问固定官方地址。遇网络错误或 502、503、504 时重试一次；不反复请求拒绝访问的地址。主文件不可用时尝试登记的备用地址。没有备用地址或全部失败时保留最近成功版本和失败原因。
3. 优先检查冲突，展开原文核对页码、税号、待遇和条件。相同文件哈希沿用已阅记录，新的内容重新提示。标记已阅不改变政策复核状态。变更进入报告仍需维护者核对修订关系、更新受控的 [税表](data/tariff_history.json) 和测试，然后发布新版本。
4. 企业用户打开已保存报告时，系统核对该账号报告引用的匹配、排除与办理来源版本，并比较同国同税号历史税表差异。提醒单独加载，不改变版本、导出文件或 AI 上下文。新增且从未引用的法规、同一文件中未提取的条文变化仍需另查。
5. 超过 30 天未成功读取会提示更新。仅按已登记原文复查，不发现所有新法规。扫描件、版式变动、截断文件及部分税号缺失时，需查看失败原因并核对原文，不能以空值表示免税。

## 命令行和定时任务

在 04_Backend 执行。除预览外，使用与 API 相同的数据库环境。下列操作不调用大模型。

```sh
.venv/bin/python scripts/tariff_sync.py
.venv/bin/python scripts/tariff_sync.py --refresh --feed th-acfta
.venv/bin/python scripts/tariff_sync.py --help
```

支持 th-base、th-acfta、id-base、id-acfta、id-bkpm 和 wto-idb。去掉指定来源会逐一请求所有来源。只读检查本地文件用 `--feed id-base --file 26.pdf --preview`，去掉 `--preview` 会向观察表写入本地样本。仅导入已核实来源的文件，程序按页面结构提取，无法证明本地文件真实性。

在 API 和单个调度进程环境均设 `TARIFF_SYNC=1`，按项目说明启动 `scripts/run_updates.py`。未设置时默认关闭。每次轮询至多挑一个到期来源，成功后 7 天再检查，失败后 24 小时再试，单来源在途锁最长 2 小时。数据库定时工作和下载分开执行。只启动前端或临时演示不会启动调度器。检查状态以实际进程和最后读取时间为准。

## WTO 接入范围

[官方分级说明](https://ttd.wto.org/en/news-blog/accessing-ttd-data-through-the-new-ttd-api)区分 STANDARD 与 PLUS。STANDARD 能查询年度通知覆盖；IDB 逐税目明细 API 需要 PLUS。通过[官方入口](https://ttd.wto.org/en/download-api)获取合法订阅后，在服务端私有环境设置 WTO_TTD_KEY。不要写进前端、仓库、命令历史或报告。

```sh
.venv/bin/python scripts/tariff_sync.py --refresh --feed wto-idb
```

使用[官方 API 文档](https://ttd.wto.org/en/api-docs)中的 GET /ttd-standard/reference/data-availability/wto-idb，仅在 api.wto.org 上附加订阅头，不跟随携带凭证的重定向。可用同一接口的原始 CSV 经 `--file` 导入。只保留 C764、C360 两国 Tariffs 行的年度及覆盖标志，不把 Imports 当成关税。没有密钥时定时任务跳过 WTO。2026-12-27 实测匿名请求返回 401，使用 STANDARD 订阅返回 200。调度器自动入库与独立请求的 CSV 哈希及两国年度标志一致。泰国 2026 年为 Yes，印尼 2026 年为 N/A。N/A 不代表税率为零。

## 验证

在 04_Backend 执行 `.venv/bin/python -m pytest -q tests/test_tariff_pipeline.py`。在[独立预览](REPRODUCE.md)上运行 [浏览器测试](../05_Frontend/tests/enterprise.cjs)，同时验证管理员看板、企业报告、权限隔离及已阅筛选。浏览器测试只应针对临时库执行。

## 商品初筛用 WTO 参考快照

[WTO STANDARD 文档](https://ttd.wto.org/en/api-docs/ttd-standard)中的两份参考表用于整车进口初筛。它们与独立更新的 IDB 通知记录分开展示。

| 来源 | 保留内容 | 用途 |
| --- | --- | --- |
| `/reference/hs-products` | HS22 的 870380、870360、870370 标识及中文短标签 | 区分仅电驱动与两类插电混动。六位码不能决定八位税号 |
| `/reference/data-availability/overall` | 泰国、印尼 MFN 与 NON-MFN 各自最近有来源的年份及来源标记 | 说明资料时效。NON-MFN 有数据不代表对中国适用优惠 |

在 04_Backend 设置环境变量 `WTO_TTD_KEY` 后，运行 `.venv/bin/python scripts/wto_reference.py`，或用 `--csv hs-products.csv overall.csv` 加载两份原始下载。脚本并行下载，检查代码、年份、来源与冲突后原子替换 `data/wto_reference.json`，保存原文件摘要和日期。中文短标签由项目维护。刷新后重启 API。该快照不参与关税计算，也不随定时 IDB 通知任务刷新。

本次核对时，关税变动清单未列出泰国和印尼。暂不下载两国的 HS 六位变动表。后续可先查 `/tariff-actions/inventory`，覆盖目标市场后再核对中国伙伴和 870380 的变动。变动均值、成员承诺税率和申报时实际适用税率应分别处理。
