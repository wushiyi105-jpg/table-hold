# Table Hold v0.1.5

AI 候位复核：只回答当前桌图能不能继续接客、卡在哪、下一班怎么接。

## 新增

- **判断**：服务端重新调用 `domain.board` 计算空桌、占用、候位、可选桌位和阻塞原因；1 组无合规桌位或最长等待 ≥30 分钟为 `high`，20–29 分钟为 `medium`，都在 20 分钟内为 `low`，无候位为 `none`。
- **解释**：先插入领域层事实，再补影响和下一步；有阻塞时不能用「可直接入座」覆盖。
- **生成交接单**：固定「当前桌图 / 需要先处理 / 交接给下一班 / 边界」四段，可编辑，保存带 `expected_revision`，旧页面 409 保留输入。
- **多步只读工具规划**：`board_context → waiting_parties → party_context → table_context → seat_basis → finish`，最多 5 步；有问题走 5 步，全部排下走 2 步。

## 页面

- `/app/review?record={id}`：发送范围确认。
- `/app/reviews/{id}`：判断、解释、工具轨迹、可编辑交接单。
- `/app/reviews/{id}/export.md`：Markdown 导出。

## 质量

- 25 passed，0 failed / 0 errors / 0 skipped；coverage 74.01%（1,153 / 1,558 lines）。
- ruff 通过；mypy 21 源文件 0 问题。
- 7 张同提交整页截图，38 项 UI 检查全 true；两条工具分支证据。

## 边界

- 复核只读，不自动入座、不清台、不改桌位配置。
- 只验证本机这次桌图和领域层规则；真实到店人数、儿童椅数量、后厨速度、客人离店时间未验证。
- 截图使用本地 OpenAI 兼容桩，不是真实模型；真实 Key、弱网、并发未验证。

