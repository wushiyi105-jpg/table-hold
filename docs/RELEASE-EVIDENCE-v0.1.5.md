# Table Hold v0.1.5 Release 证据

日期：2026-12-02。对象：`wushiyi105-jpg/table-hold`，tag `v0.1.5`，Release `465814666`。当前状态「批次已自检（v0.1.5 AI 复核已交）」，不是审核通过。

## 版本与提交

| 项 | 值 |
| --- | --- |
| 版本 | `0.1.5` |
| tag | `v0.1.5`，annotated object `eeb37c27703fbcbe636dbb88c5b7484a6e493782` |
| tag target | `e7e9a4fdae659f86cc942faecf88e3e59324b883` |
| 代码/证据提交 | `e7e9a4fdae659f86cc942faecf88e3e59324b883`（43 个文件，+4,513 / -13） |
| Release | `465814666`，https://github.com/wushiyi105-jpg/table-hold/releases/tag/v0.1.5 |
| 发布状态 | published，2026-12-02T04:27:50Z，非 draft、非 prerelease |
| 旧 tag | `v0.1.4` `c7ae833d007d286fd2be98c5e33db21944faeda7` 未移动 |

## CI

| 阶段 | run / job | 结果 |
| --- | --- | --- |
| 代码/证据提交 `e7e9a4f` | run `46809640473`，test `143216312644`，docker `143216313013` | success，25/25，coverage 74.01% |
| tag `v0.1.5` | run `46809885239`，test `143217131544`，docker `143217131076` | success，25/25，coverage 74.01% |

- 代码提交 artifact `15570032110`，5,938 bytes，digest `sha256:2f923d2887674f3b38ee4c6a210989b227a9de545de5fb61582d8ea4d83690c3`。
- tag artifact `15570331944`，5,952 bytes，digest `sha256:92fa4a79280d656e3e196eda7de022b5ebddf838970de6b5d66966a6233e7433`。
- 下载 tag artifact 复算：`pytest.xml` 25 tests / 0 failures / 0 errors / 0 skipped；`coverage.xml` line-rate 0.7401，1,153 / 1,558 lines。
- Docker job 两次均 success；本机无 Docker，容器只在 CI。

## Release 资产

12 个资产，全部 `state=uploaded`；API digest 与本地 SHA-256 全部一致。

| 资产 | bytes | SHA-256 |
| --- | --- | --- |
| `table-hold-v0.1.5-ci-coverage.xml` | 59,950 | `0f64597f98984643575ae8ec4a1aebab9edb5f6d4cadb45423eecca4bb931009` |
| `table-hold-v0.1.5-ci-pytest.xml` | 2,920 | `ef19e75dba9b74b00db7d1d3aaf6fdb636bf9147229440f9e285885ad7872d7e` |
| `table-hold-v0.1.5-ci.json` | 1,866 | `d0567d6b377add7dce98db91df21ecec9f3ebaab4bd7533e00e8c237a37d05a4` |
| `table-hold-v0.1.5-evidence.zip` | 16,343 | `8a94c3cbcb68801124f2f532995aca27535e35d793717e77e167b784e2b6bd6c` |
| `table-hold-v0.1.5-release-notes.md` | 1,635 | `c71fd2d9511ad5b7dcfbf6c28a9fcb6a99916242dc6f29fce091a20d5509528d` |
| `table-hold-v0.1.5-review-branches.json` | 899 | `6c8aa43b148865622c80155cf119456bc37ff544bcf756f0538dff591a1318be` |
| `table-hold-v0.1.5-review-ui.json` | 7,421 | `fb06161215a73976942d860c6a87e7d7e244119a41318ed58033d3795364852b` |
| `table-hold-v0.1.5-review.md` | 1,940 | `7b21b11049edd80082216e72d4c99f6cc04e58911d6c4648c4d4426461f4971a` |
| `table-hold-v0.1.5-screenshots.zip` | 1,134,227 | `795869d0dcbf144bbfa5e483a2a974d36dd073ac3cb627377f08ef2cd0d12049` |
| `table-hold-v0.1.5-sha256.txt` | 1,092 | `f130dfe597e4b9c560f836308c2e5d427d58bd3f56a95ff4b8d1989c5e118629` |
| `table-hold-v0.1.5-shots.json` | 1,627 | `6003ce8d7e8f88fc5a3d9c78dbebf0054c851baf341ce13445e77605605ce271` |
| `table-hold-v0.1.5-verification.md` | 4,931 | `ea5544f296994bd35a4801ce3d0fab30a1ca6e6a73d7924e2a19ab99339a4c3c` |

下载复核：12/12 文件重新下载后，字节数与 GitHub API digest 全部匹配；`screenshots.zip` 7 个条目逐张与 `table-hold-v0.1.5-shots.json` 的 SHA-256 全部匹配。

## 证据链

- 7 张整页截图，Playwright 驱动 Edge 无头，桌面 1280×900、手机 390×844；截图库 `dist\table-hold-v015-ui.db`，模型为本地 OpenAI 兼容桩。
- 流程：工作台 AI 复核入口 → 确认页 → 5 步复核（`board_context → waiting_parties → party_context(P2) → seat_basis → finish`）→ 首次保存 303 → 后台更新 303 → 旧页面 409 → 恢复保存 303 → Markdown 导出。
- 38 项 DOM/交互检查全 true；手机 390 页面 `scrollWidth=390`、`bodyScrollWidth=390`，轨迹表隐藏参数/错误列。
- 分支证据：有问题 5 步 `high`，全部排下 2 步 `none`。
- 版本证据：footer `Table Hold · v0.1.5`。

## 边界与已知差异

- 截图使用本地 OpenAI 兼容桩，不是真实模型；真实 Key、弱网、并发未验证。
- 真实门店、实际到店人数、儿童椅数量、后厨速度、客人离店时间和现场沟通未验证。
- 复核只读，不自动入座、不清台、不改桌位配置。
- tag target `e7e9a4f` 内的 `docs/V0.1.5-VERIFICATION.md` 记录代码提交 CI；tag CI 与 Release 下载复核由本文件补记。代码、截图和业务结果未变。
- 未标「可复验」，未调用逐仓审核脚本；审核结论由批次复核给出。
