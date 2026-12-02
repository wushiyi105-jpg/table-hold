# Table Hold

**候位桌图。六张桌的容量、儿童椅和两条合桌关系先在场；到店客组按顺序排队，店员确认后才算入座。**

Table Hold 解决一个现场时刻：门口这一队，下一张能坐哪桌。工作台上半屏是桌位平面图，下半屏是按等待时间排列的候位名单。点一组客人，所有满足容量、儿童椅和合桌关系的桌位会亮出来；没有合规桌位就明确继续候位。桌位容量、儿童椅、区域和合桌关系可以在 `/app/tables` 维护，保存后立即生效。

## 真实样例

种子现场：6 张桌、2 桌占用、4 组候位。`一家四口` 需要儿童椅，但两张有儿童椅的桌都被占用，所以它没有任何可落座方案；清台 T3 后，T3 才会成为唯一方案。这不是效果图，落地页、工作台和导出快照使用同一份 `domain/board.py` 状态。

## 跑起来

```powershell
uv sync --locked
uv run python -m table_hold demo
uv run python -m table_hold web --port 8000
```

打开 `http://127.0.0.1:8000`。数据库默认 `data/table-hold.db`，可用 `TABLE_HOLD_DB` 覆盖。

## 主流程

1. 迎宾台登记新客组：名称、人数、到店时间、迎宾备注、是否要儿童椅。
2. 点候位名单中的一组；平面图高亮可落座桌，右侧列出单桌和已配置合桌方案。
3. 店员按键确认入座；占用桌出现客组名，可清台。也可以标记过号。
4. 刷新页面仍从 SQLite 读取同一现场；每次操作写一条现场快照，可打开、导出 CSV / Markdown。

硬约束：人数不能超过桌位总座位；需要儿童椅的客组只能坐有椅的桌；只有配置过的组合（当前 T1+T2、T4+T5）才能合桌；同一张桌不能同时安排两组。满座、重复占桌会回到工作台并给出具体错误，不写新状态。

## AI 候位复核

`v0.1.5` 在桌图上加了一条只读复核线：判断当前桌图能不能继续接客、卡在哪、下一班怎么接。

1. **判断**：服务端重新调用 `domain.board` 计算空桌、占用、候位、可选桌位和阻塞原因，不信任快照里的旧数字。1 组无合规桌位或最长等待 ≥30 分钟为 `high`；20–29 分钟为 `medium`；都在 20 分钟内为 `low`；无候位为 `none`。
2. **解释**：先插入领域层事实，再补影响和下一步；有阻塞时不能用「可直接入座」覆盖。
3. **生成交接单**：固定「当前桌图 / 需要先处理 / 交接给下一班 / 边界」四段；可编辑，保存带 `expected_revision`，旧页面返回 409 并保留输入。
4. **多步只读工具规划**：`board_context → waiting_parties → party_context → table_context → seat_basis → finish`，最多 5 步；有问题走 5 步，全部排下走 2 步。

复核只读：不自动入座、不清台、不改桌位配置。发送前有确认页；只发桌号、座位、区域、占用状态、候位号、人数、等待分钟、儿童椅需求和工具返回，不发客组姓名、迎宾备注、联系方式、模型 Key、设置文件或数据库里的其他记录。真实门店、到店人数、儿童椅数量、后厨速度和客人离店时间未验证。

## 页面

| 页面 | 路径 | 用途 |
| --- | --- | --- |
| 落地页 | `/` | 桌椅预览、真实种子结果、开始入口 |
| 工作台 | `/app` | 桌位平面图、候位队列、登记、入座、过号、清台 |
| 桌位配置 | `/app/tables` | 桌位容量、区域、儿童椅与合桌关系保存 |
| 记录列表 | `/app/records` | 每次现场操作的快照 |
| 快照详情 | `/app/records/{id}` | 桌位表、候位表、指标、原始操作 |
| CSV / Markdown | `/app/records/{id}.csv`、`.md` | 可复核导出 |
| AI 助手 | `/app/assistant` | 文本 → 字段草稿，用户确认 |
| AI 复核确认 | `/app/review?record={id}` | 发送范围确认、领域层重算 |
| AI 复核结果 | `/app/reviews/{id}` | 判断、解释、工具轨迹、可编辑交接单 |
| 复核单导出 | `/app/reviews/{id}/export.md` | Markdown 复核单 |
| 设置 | `/app/settings`、`/app/settings/ai` | 本机身份与用户自带 Key |
| 帮助 | `/help` | 数据位置、失败恢复 |

## 工程

FastAPI + Jinja + SQLite + SQLAlchemy + Alembic + Pydantic + Typer，Python ≥3.10。分层为 `domain/board.py`（纯规则）、`app/service.py`（用例与快照）、`ports/`、`adapters/`、`iface/`。`domain/board.py` 不依赖 Web 或数据库，登记、入座、过号、清台都能单独复算。

```powershell
uv run ruff check .
uv run pytest
uv run alembic upgrade head
```

## 已知边界

- 本地单机版，无登录与多门店同步；一个数据库对应一个迎宾台现场。
- 桌位与合桌关系可在 `/app/tables` 修改；当前占用不会被清空；无登录与多门店同步。
- AI 助手从迎宾原文提取登记字段，回填后仍需店员核对提交；真实模型连接需用户自己的 Key，CI 只测模拟响应。
- AI 复核只读，不自动入座、不清台、不改桌位配置；它只验证本机这次桌图和领域层规则，不验证真实到店人数、儿童椅数量、后厨速度或客人离店时间。
- 真实用户试用为 0，收费假设未验证。

## 许可

MIT。

## 界面证据

以下为 `v0.1.5` 本机实跑、Playwright 驱动 Edge 无头截图的 AI 复核链路，1280 桌面视口和 390 手机视口，不是效果图：

![工作台的 AI 复核入口 1280](assets/shots/table-hold-v0.1.5-board-1280.png)

![复核前确认发送范围 1280](assets/shots/table-hold-v0.1.5-consent-1280.png)

![高风险判断、解释、5 步轨迹和复核单 1280](assets/shots/table-hold-v0.1.5-review-1280.png)

![旧页面保存返回 409 并保留输入 1280](assets/shots/table-hold-v0.1.5-review-conflict-409-1280.png)

- 7 张同提交截图、逐张 SHA-256 在 `assets/evidence/table-hold-v0.1.5-shots.json`；38 项 DOM/交互检查全 true 在 `assets/evidence/table-hold-v0.1.5-review-ui.json`。
- 截图使用本地 OpenAI 兼容桩 `scripts/local_openai_stub.py`，不是真实模型；真实 Key、弱网、并发和真实门店未验证。

`v0.1.4` 的手机完整流程仍保留：

![手机工作台 390](assets/shots/table-hold-v0.1.4-mobile-workbench-390.png)

![选中 P7 与可落座方案 390](assets/shots/table-hold-v0.1.4-mobile-selected-390.png)

![真实延迟请求中的提交中状态 390](assets/shots/table-hold-v0.1.4-mobile-seat-busy-390.png)

![旧页面抢同一张桌的 409 冲突 390](assets/shots/table-hold-v0.1.4-mobile-conflict-390.png)

- 手机 390 走完登记、入座、清台、刷新、详情导出和占桌冲突；真实 `POST /app/seat` 被延迟 1800ms，飞行中显示「提交中…」，响应 1841ms。
- 10 张同提交截图与逐张 SHA-256 在 `assets/evidence/table-hold-v0.1.4-ui.json`，说明见 `docs/UI-EVIDENCE.md`。
- v0.1.3 的 19 张桌面/手机证据仍保留在 `assets/shots/table-hold-v0.1.3-*.png`，用于桌面与桌位配置复核。

## 作者

Candice Urbanova · 邮箱 CandiceUrbanova@outlook.com
