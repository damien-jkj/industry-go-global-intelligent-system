# 远航 · 前端交互原型

依据项目计划书与 issue #3，使用 Vue 3 + Vite + Element Plus + ECharts + Axios。

```powershell
cd D:\软工管\05_Frontend
npm install
npm run dev
```

打开终端显示的地址，默认 http://127.0.0.1:5173 。构建：`npm run build`。

四个页面：首页、市场看板、合规筛查、AI 智能问答。详见 DESIGN.md。
所有政策和问答均为明确标识的演示占位；未连接真实后端或 AI。
地图为东南亚位置示意，精确世界底图待接入。接口提案见 src/api.js。

## 企业流程验收（E4）

测试只连接 127.0.0.1:8173 上带隔离标记的临时预览。需要后端 Python 环境、本地 MySQL 可执行程序、Node.js、Playwright 和 Chromium。演示账号仅用于独立库，模型关闭。以下命令从仓库根目录执行。

```sh
(cd 05_Frontend && VITE_USE_BACKEND=true VITE_API_BASE_URL=/api npm run build)
(cd 04_Backend && .venv/bin/python scripts/preview_isolated.py --report-snapshots --port 8173)
```

在另一终端运行 `node 05_Frontend/tests/enterprise.cjs`。使用已安装的 Chrome 时可设置环境变量 `CHROME_CHANNEL=chrome`。若 Playwright 已在外部安装，设置 NODE_PATH 指向其 node_modules。完成后在预览终端按 Ctrl+C 释放临时数据库。

用例覆盖 2025 年度市场选择、企业关注点、2027 年 1 月和 10 月政策窗口、补充价格、导出和回看、严格模式缺证、换国以及账号隔离。为检验快速切换账号，脚本会延迟旧会话的退出响应，登录接口和报告接口仍使用真实后端。

## 论文审核评测

后端模式下，管理员进入「资料管理 → 论文审核评测」。选择 V6（≥65）、V5（≥70）或 V4（>60）。版本选择只影响查看和离线回放。页面不会启动模型审核，也不会修改资料准入规则。

1. 盲标时核对论文来源、原摘要和待评摘要，判断能否直接入库。每条评分只接受一份团队标签，提交后锁定，不会发布论文。
2. 仅统计与当前原文匹配且有完整评分的记录，同一候选每个版本取最近一条有效评分。没有样本时不显示准确率。已有评分但尚未标注时，可先盲标再查结果。
3. 评估结果按当时的入库决定计算。阈值实验和消融实验保留风险拦截，因此即使分数达标也可能转人工。早期 V6 的实际门槛可能为 70。误判复盘列出与人工标签不一致的记录。

评测范围限于论文入库分流。问答引用、报告结论及两种模型各自的质量需要单独验证。离线回归在 04_Backend 下执行 `python -m pytest -q tests/test_evaluation.py`，测试中模拟两个模型的响应。
