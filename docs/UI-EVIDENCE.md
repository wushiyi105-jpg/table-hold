# UI 证据

## v0.1.5（当前）

7 张真实浏览器整页截图，Playwright 驱动 Edge 无头，桌面 1280×900、手机 390×844；服务 `127.0.0.1:8000`，截图库 `dist\table-hold-v015-ui.db`，模型为本地 OpenAI 兼容桩 `scripts/local_openai_stub.py`。逐张字节数、尺寸和 SHA-256 在 `assets/evidence/table-hold-v0.1.5-shots.json`，38 项 DOM/交互检查在 `assets/evidence/table-hold-v0.1.5-review-ui.json`，全部 `true`。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `table-hold-v0.1.5-board-1280.png` | 1280 | 工作台，右上「AI 复核这张桌图」入口，源快照 499650128638 |
| `table-hold-v0.1.5-consent-1280.png` | 1280 | 复核前确认页，「会发送 / 不会发送」两栏，不含客组姓名 |
| `table-hold-v0.1.5-review-1280.png` | 1280 | 高风险判断、解释、5 步工具轨迹、四段可编辑交接单 |
| `table-hold-v0.1.5-review-saved-1280.png` | 1280 | 首次保存后 revision 2，标题保留 |
| `table-hold-v0.1.5-review-conflict-409-1280.png` | 1280 | 后台先更新到 revision 3，旧页面保存返回 409，保留输入并回填 revision 3 |
| `table-hold-v0.1.5-review-recovered-1280.png` | 1280 | 冲突后再次保存成功，revision 4 |
| `table-hold-v0.1.5-review-390.png` | 390 | 手机整页，单列；轨迹表隐藏参数/错误列，页面无横向溢出 |

## 已核对（v0.1.5）

- 复核链路：工作台入口带源快照 → 确认页显示发送/不发送范围 → `POST /app/review` 生成新记录 → 结果页 5 步轨迹、`HIGH` 判断、P2 可见 → 首次保存 303 → 后台更新 303 → 旧页面 409 → 恢复后 303。
- 38 项检查全部 true：工作台、确认页、结果页、保存后、409、恢复后、手机 390 的横向溢出检查均通过；7 张截图均生成且大于 1,000 bytes。
- Markdown 导出含「当前桌图 / 需要先处理 / 交接给下一班 / 边界」和「工具轨迹」，不含客组姓名「两位女士」；导出 1,940 bytes，SHA-256 `7b21b11049edd80082216e72d4c99f6cc04e58911d6c4648c4d4426461f4971a`。
- 工具轨迹为 `board_context → waiting_parties → party_context(P2) → seat_basis → finish`，5 步 `finished`；分支脚本另跑出全部排下 2 步 `board_context → finish`，见 `assets/evidence/table-hold-v0.1.5-review-branches.json`。

## 未覆盖 / 限定（v0.1.5）

- 桌面和手机均为 Playwright + Edge 模拟，不是真机；手机截图是整页长图，不是单屏截图。
- 模型是本地桩，不是真实模型；真实 Key、弱网、并发、真实门店、到店人数、儿童椅数量、后厨速度和客人离店时间均未验证。
- 截图数据库是 `dist\table-hold-v015-ui.db`，不是生产库；截图后已恢复原设置。

## v0.1.4（历史）

10 张真实浏览器截图，Playwright 驱动 Chrome，视口 390×844（`is_mobile=true`、`has_touch=true`），服务 `127.0.0.1:8045`，代码为本版工作树，库为隔离临时库 `D:\agent-portfolio\_new24\_tmp\table-hold-v014\table-hold-v014.db`。逐张字节数和 SHA-256 在 `assets/evidence/table-hold-v0.1.4-ui.json`。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `table-hold-v0.1.4-mobile-workbench-390.png` | 390 | 重置后的手机工作台，4 空 / 2 占用 / 4 候位 |
| `table-hold-v0.1.4-mobile-register-filled-390.png` | 390 | 登记表单填入「手机新客」、2 人、手机完整流程 |
| `table-hold-v0.1.4-mobile-registered-390.png` | 390 | 登记成功提示「已登记 P7，可继续安排桌位」 |
| `table-hold-v0.1.4-mobile-selected-390.png` | 390 | 选中 P7，T1/T2/T4/T1+T2 四个可落座方案 |
| `table-hold-v0.1.4-mobile-seat-busy-390.png` | 390 | 真实延迟 POST 飞行中的 T1「提交中…」 |
| `table-hold-v0.1.4-mobile-seated-390.png` | 390 | 入座成功提示「手机新客 已入座 T1」 |
| `table-hold-v0.1.4-mobile-cleared-390.png` | 390 | 清台提示「T1 已清台，重新可安排」 |
| `table-hold-v0.1.4-mobile-refreshed-390.png` | 390 | 刷新后 T1 仍为空桌，候位队列无 P7 |
| `table-hold-v0.1.4-mobile-record-390.png` | 390 | 清台记录详情，T1 空桌与 T1+T2 合桌列可见 |
| `table-hold-v0.1.4-mobile-conflict-390.png` | 390 | 旧页面提交 T1 返回 409「T1 已被占用（手机后到客）」 |

## 已核对（v0.1.4）

- 真实延迟请求：Playwright 路由把实际 `POST /app/seat` 延迟 1800ms；请求从 `http://127.0.0.1:8045/app?party=P7` 发出，服务端返回 303，响应耗时 1841ms；飞行中按钮文本为 `T1 / 2 座 · 窗边 / 提交中…`，不是合成 submit。
- 登记 → 入座 → 清台 → 刷新：P7 登记后入座 T1，清台后刷新，T1 状态为「空桌」，P7 不再出现在候位队列。
- 导出：记录 `3b3a188490f2`，CSV 530 bytes / 10 行，Markdown 793 bytes；CSV 和 Markdown 都来自同一服务端记录，T1 为「空桌」，T1+T2 合桌列保留。
- 冲突：旧页面仍保留 P7 前选中的 P1 与 T1 按钮；P7 先坐 T1 后，旧页面提交 P1 得到 409，页面显示「T1 已被占用（手机后到客）」。
- 所有 10 张均为 390×844 视口截图；没有使用整页长截图。

## 未覆盖 / 限定（v0.1.4）

- 手机为 Playwright + Chrome 模拟，不是真实手机或系统软键盘；真实用户 0。
- 延迟由浏览器侧路由拦截制造，不是运营商弱网；但请求是实际 POST，服务端实际处理并返回 303。
- 真实模型 Key 0；本版不重跑 AI 草稿页。
- 本版业务规则与 v0.1.3 相同，仅补证据、版本文档。

## v0.1.3（历史）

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

## 真实路由截图（D5）

- 截图不是离线模板渲染：同提交启动 uvicorn，SQLite 中创建真实暂停任务，Playwright 访问 `/app/review-tasks/{task_id}`。
- 宽度：1280 / 768 / 390 / 360；证据 JSON 同时记录取消 POST、恢复 POST 与完成态页面检查。
