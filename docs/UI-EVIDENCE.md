# UI 证据

## v0.1.3（当前）

19 张真实浏览器截图，Playwright 驱动 Chrome，来自代码提交 `8d6e03b` 的本机服务 `127.0.0.1:8038`。逐张字节数和 SHA-256 在 `assets/evidence/table-hold-v0.1.3-ui.json`。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `table-hold-v0.1.3-workbench-1280.png` | 1280 | 种子现场，4 空 / 2 占用 / 4 候位，T1+T2 与 T4+T5 两条合桌关系 |
| `table-hold-v0.1.3-landing-1280.png` | 1280 | 落地页，六桌预览 |
| `table-hold-v0.1.3-selected-1280.png` | 1280 | 选中 P1，T1/T2/T4/T1+T2 可落座 |
| `table-hold-v0.1.3-config-1280.png` | 1280 | 桌位配置页，六行、座位/区域/儿童椅/合桌组 |
| `table-hold-v0.1.3-config-saved-1280.png` | 1280 | 保存后提示「桌位配置已保存」 |
| `table-hold-v0.1.3-seated-1280.png` | 1280 | P1 两位女士入座 T1 |
| `table-hold-v0.1.3-child-fit-1280.png` | 1280 | 清台 T3 后，一家四口只剩 T3 合规 |
| `table-hold-v0.1.3-family-seated-1280.png` | 1280 | 一家四口入座 T3 |
| `table-hold-v0.1.3-registered-1280.png` | 1280 | 新客两人登记为 P7 |
| `table-hold-v0.1.3-result-1280.png` | 1280 | 详情快照，6 桌表与候位表 |
| `table-hold-v0.1.3-settings-1280.png` | 1280 | 设置页，本机身份和模型 Key 掩码 |
| `table-hold-v0.1.3-measure-1280.png` | 1280 | 44px 触区测量现场 |
| `table-hold-v0.1.3-blocked-1280.png` | 1280 | P7 重复占 T1，409「T1 已被占用（两位女士）」 |
| `table-hold-v0.1.3-workbench-390.png` | 390 | 手机工作台，单列 |
| `table-hold-v0.1.3-config-390.png` | 390 | 手机桌位配置页 |
| `table-hold-v0.1.3-focus-390.png` | 390×520 | 输入框聚焦，`visualViewport.height=520` |
| `table-hold-v0.1.3-workbench-360.png` | 360 | 最窄工作台，单列 |
| `table-hold-v0.1.3-slow-390.png` | 390 | T1 按钮「提交中…」忙态 |
| `table-hold-v0.1.3-result-390.png` | 390 | 手机详情，三指标与 T4+T5 合桌列 |

## 已核对

- 44px：登记按钮 `249.4×44`，入座方案按钮 `251.4×57.9`，导航链接 `39×44`；输入框与按钮不靠 hover 才能用。
- 390×520 聚焦：`activeElement=name`，`scale=1`，输入框可见且操作区不被遮挡。
- 桌位配置：六张桌的座位、区域、儿童椅、合桌组可保存；保存后 T1+T2 与 T4+T5 都出现在工作台和详情表。
- 重复占桌：P1 坐 T1 后，P7 的 T1 提交返回 409，页面顶部显示具体占用客组。
- 详情导出：记录 `2a9ebd43ac16`，CSV 10 行、Markdown 752 bytes；T4/T5 合桌列生效。
- 手机 390/360 均为单列；桌图和按钮保持可点，未出现横向溢出。

## 未覆盖 / 限定

- 手机键盘截图为 CSS 视口 390×520，不是真实系统软键盘；真实手机人工试用 0。
- 「提交中…」截图用合成 submit 事件触发，**没有发送 POST，也不是真实网络限速**；只证明页面忙态反馈，不冒充弱网实测。
- 真实用户 0、真实模型 Key 0；AI 草稿页未在本版重跑。

## v0.1.2（历史）

旧证据 16 张，对应代码 `5bd4752`，保留在 `assets/shots/table-hold-*.png` 与旧 Release `461887883`。旧版只配置 T1+T2，且占桌存在并发覆盖风险，不应作为 v0.1.3 的验收证据。
