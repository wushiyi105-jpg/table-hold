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
- 真实用户试用为 0，收费假设未验证。

## 许可

MIT。

## 界面证据

以下为本机实跑、Playwright + Chrome 无头截图的 v0.1.4 手机完整流程，视口 390×844，不是效果图：

![手机工作台 390](assets/shots/table-hold-v0.1.4-mobile-workbench-390.png)

![选中 P7 与可落座方案 390](assets/shots/table-hold-v0.1.4-mobile-selected-390.png)

![真实延迟请求中的提交中状态 390](assets/shots/table-hold-v0.1.4-mobile-seat-busy-390.png)

![旧页面抢同一张桌的 409 冲突 390](assets/shots/table-hold-v0.1.4-mobile-conflict-390.png)

- 手机 390 走完登记、入座、清台、刷新、详情导出和占桌冲突；真实 `POST /app/seat` 被延迟 1800ms，飞行中显示「提交中…」，响应 1841ms。
- 10 张同提交截图与逐张 SHA-256 在 `assets/evidence/table-hold-v0.1.4-ui.json`，说明见 `docs/UI-EVIDENCE.md`。
- v0.1.3 的 19 张桌面/手机证据仍保留在 `assets/shots/table-hold-v0.1.3-*.png`，用于桌面与桌位配置复核。

## 作者

Candice Urbanova · 邮箱 CandiceUrbanova@outlook.com
