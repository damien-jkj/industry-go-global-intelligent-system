# 远航前端

使用 Vue 3、Vite、Element Plus、ECharts 和 Axios。分离启动请按[项目说明](../README.md)运行 API，或用[组员启动脚本](../04_Backend/TEAM_DEMO.md)在同一端口提供网页和 API。

在 05_Frontend 目录运行以下命令。Windows PowerShell 的变量写法见项目说明。

```sh
npm ci
VITE_USE_BACKEND=true VITE_API_BASE_URL=http://127.0.0.1:8000/api npm run dev
node --test tests/*.test.js
```

## 桌面端复验

按照[隔离预览](../04_Backend/REPRODUCE.md)先构建同源前端，再使用临时 MySQL 和年度快照启动 8173 端口。浏览器脚本要求 Node 能加载 Playwright 且已安装 Chrome。两套脚本会检查隔离标记，禁止在日常数据库上运行。

```sh
CHROME_CHANNEL=chrome node tests/enterprise.cjs
CHROME_CHANNEL=chrome node tests/integration.cjs
```

第一套检查会话、权限、审核、指标、商品筛查和报告版本。第二套检查首页、市场排名、国别简报、准入、问答和 Word 导出。完整复验前应重新启动临时库，以免上次的已阅标记影响断言。
