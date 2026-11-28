# UI 证据

本仓 16 张真实浏览器截图，均由 Playwright 驱动 Chrome、按 CSS 视口尺寸截取，截图来自 v0.1.2 操作现场。

| 文件 | 视口 | 页面 | 现场状态 |
| --- | --- | --- | --- |
| `assets/shots/table-hold-landing-1280.png` | 1280 | 落地页 | 六桌预览、2 桌占用、4 组候位 |
| `assets/shots/table-hold-workbench-1280.png` | 1280 | 工作台 | 种子现场，4 空桌 / 2 占用 / 4 候位 |
| `assets/shots/table-hold-selected-1280.png` | 1280 | 工作台 | 选中两位女士，T1/T2/T4/T5/T1+T2 高亮 |
| `assets/shots/table-hold-seated-1280.png` | 1280 | 工作台 | 两位女士入座 T1 |
| `assets/shots/table-hold-child-fit-1280.png` | 1280 | 工作台 | 清台 T3 后，一家四口只剩 T3 合规 |
| `assets/shots/table-hold-family-seated-1280.png` | 1280 | 工作台 | 一家四口入座 T3 |
| `assets/shots/table-hold-registered-1280.png` | 1280 | 工作台 | 新客两人登记候位 |
| `assets/shots/table-hold-workbench-768.png` | 768 | 工作台 | 种子现场，桌图两列 |
| `assets/shots/table-hold-workbench-390.png` | 390 | 工作台 | 种子现场，单列 |
| `assets/shots/table-hold-workbench-360.png` | 360 | 工作台 | 种子现场，单列 |
| `assets/shots/table-hold-result-1280.png` | 1280 | 快照详情 | 最新现场快照、桌位表、候位表 |
| `assets/shots/table-hold-result-768.png` | 768 | 快照详情 | 同一快照 |
| `assets/shots/table-hold-result-390.png` | 390 | 快照详情 | 同一快照，三指标横排 |
| `assets/shots/table-hold-result-360.png` | 360 | 快照详情 | 同一快照 |
| `assets/shots/table-hold-blocked-1280.png` | 1280 | 工作台 | 重复占桌 409：T1 已被占用（两位女士） |
| `assets/shots/table-hold-settings-390.png` | 390 | 设置 | 本机身份与模型 Key 掩码 |

## 已核对的交互

- 登记「新客两人」后进入候位队列，选中后只列出 T2、T4 两个合规单桌；确认入座写占用。
- 选中两位女士高亮 T1、T2、T4、T5 与 T1+T2 合桌；点 T1 后平面图改写为占用。
- 清台 T3 后，需要儿童椅的一家四口出现唯一方案 T3；入座后 T3 显示一家四口。
- 重复把后到客安排到 T1 时返回 409，页面显示「T1 已被占用（两位女士）」，不生成新快照。
- 刷新页面仍显示上一步的占用和候位，证明 SQLite 恢复链路。
- 快照详情保留桌位表与候位表；CSV 导出为同一现场的可复核数据，Markdown 导出含同一指标。
- 设置页显示本机身份和模型 Key 掩码；保存路径为 `data/settings.json`。

## 未覆盖

- 真实用户试用、真实模型连接、弱网和手机键盘展开仍需实测。
- 真实桌位编辑器和多门店同步未做；当前桌位来自种子固定配置。
