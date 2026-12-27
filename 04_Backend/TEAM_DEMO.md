# 组员在自己电脑上演示远航

使用包含 `04_Backend/scripts/team_demo.py` 的源码包或分支。安装 Python 3.12 与 Node.js 24（含 npm），在仓库根目录打开终端。此入口将前后端放在同一个本机端口，用临时 SQLite 载入资料和年度快照，无须配置 MySQL。正式部署和 MySQL 验收仍按[项目说明](../README.md)执行。

**推荐按下方命令以 AI 模式启动。** 两个平台的命令均已包含 `--ai`。请准备个人 DeepSeek API Key，调用可能计费，请勿输入敏感信息。没有密钥时可去掉 `--ai`，使用免费本地模式。

## 从压缩包开始

若解压时出现 `Illegal byte sequence` 或中文文件名乱码，请在压缩包所在目录用 Python 解压到新文件夹。以下命令以独立复验包为例，其他版本请换成下载的 ZIP 文件名。已通过 Git 获取代码的组员直接进入仓库根目录。

- macOS / Linux 运行 `python3.12 -m zipfile -e yuanhang-demo.zip demo`。
- Windows PowerShell 运行 `py -3.12 -m zipfile -e yuanhang-demo.zip demo`。
- 运行 `cd demo/yuanhang`，确认能看到 `04_Backend` 和 `05_Frontend` 后，执行对应平台的首次运行命令。

## Windows PowerShell 首次运行

```powershell
cd 04_Backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe scripts/team_demo.py --build --ai
```

## macOS 或 Linux 首次运行

```sh
cd 04_Backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python scripts/team_demo.py --build --ai
```

首次构建需要联网安装前端依赖。以后在 `04_Backend` 目录重复最后一行，保留 `--ai`，去掉 `--build` 即可。更新前端后重新加上它。端口冲突可加 `--port 8175`。

## 费用和密钥

- 登录后打开“AI 研究助手 → 设置”，在“自动识别问题”下查看回答方式。可在“智能分析 · DeepSeek”和“资料直查 · 免费”之间切换。仅切换问答方式不会关闭其他页面的 AI 功能。
- 使用 `--ai` 时优先读取当前终端的 DEEPSEEK_API_KEY。未设置则在构建完成后隐藏输入。请核对所用账户。启动器不写密钥文件。不要把密钥发到群里、写进前端、提交到 Git 或放进源码包。
- 每人独立运行，个人账户结算。共用后端的所有用户会共用该服务的密钥。演示服务仅监听本机，不要暴露到公网。
- 真实调用会向 DeepSeek Flash 发送问题及相关资料，可能计费。日常应用没有验收脚本的调用上限。报告中企业说明与报价需各自授权。双模型资料审核还需要其他服务，本入口不启用。

## 一次演示

打开 [本机演示](http://127.0.0.1:8174/)，企业账号为 `enterprise`，密码为 `Demo123!`。

1. 登录后选择“商品准入 → 查看泰国国别分析”，选择 2025 年，在“调整范围与关注点”选择探索模式，扫描后查看销量及来源。可选 AI 研判。AI 研究助手可单独询问泰国电动乘用车年度销量和统计口径。
2. 点击“核查泰国商品准入”，选择全新纯电乘用整车、一般贸易出口、2027 年 1 月，系统自动筛查后，编制泰国报告。基础报告不调用模型。
3. 可选 AI 解读。先检查发送范围，再确认生成。若模型输出未通过校验，原报告仍可使用。请勿连续反复提交。
4. 在报告末尾改为 2027 年 10 月，补充“拟向曼谷车队试销，尚无当地售后伙伴”，生成新版。对比政策窗口，再决定是否授权本版企业说明进行研判。
5. 退出前分别导出报告和需要保留的解读。在终端按 Ctrl+C 停止，临时数据库随之释放。若需长期保留版本，请按主说明使用 MySQL。
