# Table Hold v0.1.4 Release 证据

日期：2026-12-01。对象：`wushiyi105-jpg/table-hold`，tag `v0.1.4`，Release `464680098`。当前状态「批次已自检（v0.1.4 补件已交）」，不是审核通过。

## 版本与提交

| 项 | 值 |
| --- | --- |
| 版本 | `0.1.4` |
| tag | `v0.1.4`，annotated object `c7ae833d007d286fd2be98c5e33db21944faeda7` |
| tag target | `cd045cb6d8e3b502bb20ad7e4a739f8da3d881c4` |
| 代码/证据提交 | `b75c3e1100e895890c65abcdbebd9c923a7d5217`（23 个文件，+573 / -17） |
| CI 证据提交 | `cd045cb6d8e3b502bb20ad7e4a739f8da3d881c4` |
| Release | `464680098`，https://github.com/wushiyi105-jpg/table-hold/releases/tag/v0.1.4 |
| 发布状态 | published，2026-12-01T11:34:03Z，非 draft、非 prerelease |
| 旧 tag | `v0.1.3` `c79c91419e22b802e1230e2837c80232beeae289` 未移动 |

## CI

| 阶段 | run / job | 结果 |
| --- | --- | --- |
| 代码/证据提交 `b75c3e1` | run `46636744943`，test `142605120621`，docker `142605121401` | success，19/19，coverage 73.94% |
| CI 证据提交 `cd045cb` | run `46636999153`，test `142606037810`，docker `142606038065` | success |
| tag `v0.1.4` | run `46637182912`，test `142606649198`，docker `142606648945` | success，19/19，coverage 73.94% |

- tag run artifact `15483770656`，`pytest-report`，4,182 bytes，digest `sha256:aa0bd7930baea8b66e674cfcdeadc36d880fafcdaeca9a764561b9e9d6b74196`。
- 下载 artifact 后复算：`pytest.xml` 19 tests / 0 failures / 0 errors / 0 skipped；`coverage.xml` line-rate 0.7394，729 / 986 lines；`pytest.log` 782 bytes。
- Docker job 两次均 success；本机无 Docker，容器只在 CI。

## Release 资产

10 个资产，全部 `state=uploaded`；API digest 与本地 SHA-256 全部一致。

| # | 资产 | bytes | SHA-256 |
| --- | --- | --- | --- |
| 1 | `table-hold-mobile-v0.1.4.csv` | 530 | `56e279296b8a1e61d78dd0a9405b0303e780f194883abfc31e5abe44a8cc0e32` |
| 2 | `table-hold-mobile-v0.1.4.md` | 793 | `c912d38a33b2c919ba9bebb887c7ef730734f0e9343c04f255ddea1676d640fa` |
| 3 | `table-hold-v0.1.4-ci-coverage.xml` | 39,276 | `1ba2181f15df185e70bd5dd7058014fd7d8cc4f6762f96981c82b3fea00734a1` |
| 4 | `table-hold-v0.1.4-ci-pytest.log` | 782 | `025bf386af0a352abb7beb1ed4989863b731fd543a4d1b66e7833659eaf9447e` |
| 5 | `table-hold-v0.1.4-ci-pytest.xml` | 2,229 | `36b11db93db6783b5c95a96493118262b8bd730414be6721852075cfc20eacaa` |
| 6 | `table-hold-v0.1.4-ci.json` | 2,912 | `c4370556196ce45d0481d467319d3d7bf17a8aa593cef80a2dffcb0bba71dc13` |
| 7 | `table-hold-v0.1.4-screenshots.zip` | 343,398 | `e4d1241f18e77e7e5a499dbd841ff9c16f7deb370ac555a120d4c366f31c0367` |
| 8 | `table-hold-v0.1.4-sha256.txt` | 878 | `5562f4b143f0253fdda9bed8388be184dd8097bcaab61f10c9e953eef233ee4b` |
| 9 | `table-hold-v0.1.4-ui.json` | 3,930 | `e3e4e77a6ab16a2e96fd6393e98a00bd43febd855c22e8da928078fe46385398` |
| 10 | `table-hold-v0.1.4-verification.md` | 5,679 | `36377dce497238b11ee4a172d05ae9a7d6f22f953afb3629c9d18843eec27a1a` |

下载复核：10/10 文件重新下载后，字节数与 GitHub API digest 全部匹配；`screenshots.zip` 10 个条目逐张与 `table-hold-v0.1.4-ui.json` 的 bytes/SHA-256 全部匹配；CSV 11 行（表头 + 6 桌 + 4 候位），Markdown 含 T1 与空桌；下载 JUnit 19/19、coverage 0.7394。

## 证据链

- 10 张 390×844 视口截图，Playwright + Chrome，隔离库 `D:\agent-portfolio\_new24\_tmp\table-hold-v014\table-hold-v014.db`。
- 流程：P7 登记 → 选中 P7 → 真实 `POST /app/seat` 延迟 1800ms → 303 + 1841ms → 清台 → 刷新 → 记录 `3b3a188490f2` 导出 → 旧页面抢 T1 409。
- 忙态截图由 CDP 在请求飞行中截取，按钮文本 `T1 / 2 座 · 窗边 / 提交中…`；不是合成 submit。
- 版本证据：footer `Table Hold · v0.1.4`。

## 边界与已知差异

- 手机为 Playwright + Chrome 模拟，不是真机；真实用户 0、真实模型 Key 0。
- 延迟由浏览器侧路由拦截制造，不是运营商弱网；但请求是实际 POST，服务端实际处理并返回 303。
- 业务规则和数据库模型与 v0.1.3 相同；本版只补证据、版本号和文档，不能把旧版业务缺陷说成已修。
- tag target `cd045cb` 内的 `assets/evidence/table-hold-v0.1.4-ci.json` 只记录首轮 CI run `46636744943`；Release 资产中的同名文件在发布时更新为同时记录 code/docs/tag 三套 run（2,912 bytes）。代码、截图和业务结果未变。
- `tag` 源内的 `V0.1.4-VERIFICATION.md` 记录首轮 CI；本文件是发布后证据，额外记录 tag CI 与 Release 下载复核。
- 未标「可复验」，未调用逐仓审核脚本；审核结论由批次复核给出。
