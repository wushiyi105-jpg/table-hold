# Table Hold v0.1.3 Release 证据

日期：2026-11-29。对象：`wushiyi105-jpg/table-hold`，tag `v0.1.3`，Release `462410053`。当前状态「批次已自检，待批次复核」。

## 版本对象

| 项 | 值 |
| --- | --- |
| 代码提交 | `8d6e03b7ea9fc0e4bcb4936e4dbfbfd9bd7726e8` |
| annotated tag object | `c79c91419e22b802e1230e2837c80232beeae289` |
| tag target | `8d6e03b7ea9fc0e4bcb4936e4dbfbfd9bd7726e8` |
| tagger / 时间 | shiyi / 2026-11-29T14:25:15Z |
| Release ID / 名称 | `462410053` / `table-hold v0.1.3 — atomic seating & table config` |
| Release target | `8d6e03b7ea9fc0e4bcb4936e4dbfbfd9bd7726e8` |
| 发布 / 更新 | `published_at=2026-11-29T14:28:06Z`，`updated_at=2026-11-29T14:28:28Z` |
| 资产 | 10 个新增/变更件，全部 uploaded；没有重复上传 v0.1.2 的 7 个未变件 |
| Release URL | https://github.com/wushiyi105-jpg/table-hold/releases/tag/v0.1.3 |

## tag CI

- run `46272737980`，分支 `v0.1.3`，head `8d6e03b`，`completed/success`，开始 `2026-11-29T14:25:20Z`，结束 `14:25:51Z`。
- test job `141377054196` success；docker job `141377053889` success。
- JUnit：19 tests、0 failures、0 errors、0 skipped；`pytest.xml` 为 2229 bytes。
- coverage：986 lines valid、729 covered、73.94%；`coverage-v0.1.3-ci.xml` 39276 bytes。
- ruff、mypy（20 source files）、pip-audit 全过；空库与 v0.1.2 样本库升级均成功。
- 工件 `pytest-report` ID `15315155373`、4183 bytes、digest `sha256:69718ecb2c793bb447af1aac00ed31a911de2ea45d42033562e58a582e654212`。
- Docker：容器内 `/app/table_hold/__init__.py` 可导入，`GET /app HTTP/1.1 200 OK`，容器镜像 ID `90ce8b6c635d8e85b79154a8603a1cff6908175611092f2e2b8b465d5b101cb8`。

## 10 个资产

下载前缀：`https://github.com/wushiyi105-jpg/table-hold/releases/download/v0.1.3/<资产名>`。10 个文件均已从 `browser_download_url` 重新下载，字节数与 GitHub `digest` 全部匹配（`all_match=true`），结果在 `data/ci-v013/redownload-verify.json`。

| # | 资产 | 字节 | GitHub digest | 资产 ID |
| --- | --- | ---: | --- | ---: |
| 1 | `ci-run-46272737980.log` | 55542 | `sha256:773a6102586b098b3b6f3cbeeb800d2ea36a5d2f49167996da0e6748c524c746` | 808665499 |
| 2 | `ci-run.txt` | 854 | `sha256:a8a61ddbbff9d3186ec01ded6247a9ed865040f62c4dab4578de49264fee782d` | 808665589 |
| 3 | `coverage-v0.1.3-ci.xml` | 39276 | `sha256:38894e51180cfc805f0faf3c438a58c6d5ec6c477106ed85956c92ce6619aa02` | 808665678 |
| 4 | `junit-v0.1.3-ci.xml` | 2229 | `sha256:d1bf84c4a7294750d30f8e1db5f89f515598ac9200dba5a1256c7a56c6a4d5e5` | 808665794 |
| 5 | `legacy-v0.1.3-ci-checks.txt` | 817 | `sha256:4258e59c06c4b7205aa1159cecdd9de49e56636fd0c6d9dc819ef30eebb0800c` | 808665886 |
| 6 | `SHA256SUMS-v0.1.3.txt` | 814 | `sha256:88e3e79d21de04a42a5419f0d2ff0ff8f003a3cd23c8cc0f84225fc0cbcc8493` | 808666350 |
| 7 | `table-hold-floor-v0.1.3.csv` | 479 | `sha256:2803f0914a88f6f073cbbc50eef444491027a43f896012993c1afdca4ecb8625` | 808665955 |
| 8 | `table-hold-floor-v0.1.3.md` | 752 | `sha256:85c8ac2b10d8e70a4d8cea09340aeb713d471947d0bc129bb73ebe4d7746d058` | 808666034 |
| 9 | `table-hold-v0.1.3-screenshots.zip` | 1658539 | `sha256:29c45a2e34a98c02ef2b9600d06de20f1c50312fa9c4b689044552b71d1e1989` | 808666117 |
| 10 | `table-hold-v0.1.3-ui.json` | 4593 | `sha256:fafbe2b9f6a420044a6e5879c265484a52369abb8e105a80b4d7f4581ca9cf53` | 808666288 |

为什么只有 10 个：本版只替换证据和门禁，不重复上传 v0.1.2 的旧截图与旧 PDF/CSV。v0.1.2 的 7 个资产仍在 Release `461887883`，tag object `163655e255fa2e6b34c065e118b00022477fc27c`、target `5bd4752`，`updated_at=2026-11-28T21:57:40Z` 未变。

## 证据内容

- `table-hold-v0.1.3-ui.json`：19 张截图逐张 hash、44px 测量、键盘焦点、409、详情记录 `2a9ebd43ac16`、CSV/MD 摘要。
- `table-hold-v0.1.3-screenshots.zip`：19 张 1280/390/360 PNG。
- `table-hold-floor-v0.1.3.csv` / `.md`：同一现场导出；CSV 10 行，T4/T5 合桌列生效。
- `legacy-v0.1.3-ci-checks.txt`：v0.1.2 样本库 36 条记录升级后仍可读。
- `ci-run-46272737980.log` / `ci-run.txt`：tag CI 逐 job 日志和摘要。

## 边界

- 真实用户 0、真实模型 Key 0；不宣称 UI 24/30 或模型能力签收。
- UI 为 Playwright 模拟，不是真实手机人工试用；慢网忙态由合成 submit 事件触发，不是网络限速。
- 本机无 Docker；容器 `/app` 只在 tag CI 验证。
