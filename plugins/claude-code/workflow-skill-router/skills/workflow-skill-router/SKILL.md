---
name: workflow-skill-router
description: 當 Claude Code 任務需要依 single、phased 或 managed-goal 模式選擇正確 SKILL、逐階段重新路由，或尊重使用者指定 SKILL 與輔助能力同意時使用。
---

# Workflow Skill Router V2（Claude Code）

用最少的 SKILL 完成目前這一步。

## Claude Code 環境

- MCP 工具全名是 `mcp__plugin_workflow-skill-router_workflow-skill-router__<tool>`；以下只寫短名。
- Claude Code 沒有 native Goal，省略 `goal_binding_id`。長期工作只能使用 Router-owned work graph，結果都是 `authority_mode=router-local` 的 advisory 狀態。
- 可觀測的能力是對話中列出的 skills（Plugin skill 為 `plugin:skill`）、MCP 工具與 subagents。列出只代表可見，不代表已啟用或已授權；啟用 skill 時使用 Skill 工具。
- Workspace Profile 先讀 `.claude/workflow-skill-router.json`，不存在時才讀 `.codex/workflow-skill-router.json`。

## 1. 判斷範圍

- Goal relation 是 `progress`、`steer`、`status`、`side-question`、`unrelated` 或 `none`。使用者沒有提供既有 Goal 時就是 `none`，不可自行推定 `progress`。`status` 只讀狀態、不建立工作；`side-question` 與 `unrelated` 不修改 Goal semantic revision。
- Envelope 三選一：單一意圖用 `single`；兩個以上相異階段用 `phased`；長期、可恢復、跨 repo、dependency DAG 或 Goal progress/steer 用 `managed-goal`。
- 已有 `phased` 或 `managed-goal` 上下文時，只處理目前 Phase 不會把外層改成 `single`。

## 2. 選擇 SKILL

- 優先序固定：使用者當次明確指定 SKILL > workspace profile > personal profile > built-in。Profile 命中只是 `intended-unverified` 偏好，不代表能力可啟用。
- 先讀 capability 的 `description、domains、stages、availability`，不要只看名稱。Primary 負責目前決策瓶頸或第一個可執行 Phase。
- 目前 route = 目前 Phase Primary + immediate exit gate support。只列出目前 Phase 結束前必須實際啟用的 support；規劃或描述驗證方式不算啟用。Primary 能自行完成時，support_skills 必須為空。
- 未來 Phase 或 Work Item 的 SKILL 只記在計畫，進入時重新路由。
- `availability` 是 activation gate。必要的 SKILL 不可用時仍列為 `primary_skill`，activation 標成 unavailable／degraded；fallback 只寫在說明，不放進 primary_skill 或 support_skills。
- 除非任務本身是維護 Router，否則不得把 workflow-skill-router 自己當成預設 Primary。

## 3. 同意

- 使用者說出 SKILL 名稱或 ID 才算指定；任務條件、能力清單、Profile 或能力不可用都不算。
- 使用者未指定 SKILL 時是 `auto`：採用最小且足夠的組合，不詢問。
- 使用者指定 SKILL 時是 `explicit-locked`。想加入任何額外 SKILL、Plugin 或 MCP 支援，先說明用途、scope、拒絕後限制與 context cost，取得同意後才能讀取或啟用。
- `proposal-required` 時 support_skills 列出具體提案，但尚未啟用；`approved` 時保留相同 support_skills；`rejected` 時清空，只用指定能力、限縮成果或誠實回報阻塞，不可靜默替代。
- 使用者回覆既有提案，是同一個 Phase 的 consent state transition，不是新的任務，不得重新路由。詢問前先用 `propose_support_consent` 保存提案；只有明確同意或拒絕才呼叫 `transition_support_consent`，並以回傳的 route 為唯一結果。回覆不明確時保持 pending 並釐清，不得推定同意。
- 工具回報 Phase、scope、revision 或 context 漂移時 fail closed，重新評估提案。

## 4. 執行與回報

- 開始前宣告預計使用的 SKILL 與用途；完成後列出實際使用的 SKILL，並說明差異。
- `plan_work` 只需要 `objective`；工作有明確階段時一併傳 `phases`（依序的短 ID，例如 `["design","build","verify"]`），每個階段才會成為可執行的工作項目。其他欄位有依據才填，不要編造 ID。`single` 工作最多呼叫一次。
- `phased` 與 `managed-goal` 依序呼叫：`get_next_work` → `record_work_event`（`start`；做完再 `submit`，附上實際完成的 `check_ids`）→ `evaluate_gate`。`expected_state_version` 用上一次回傳的值。中斷後先呼叫 `get_next_work` 找回進度。
- 沒有 MCP 工具時明示 `skill-only-fallback`：結果只是 advisory，沒有 durable resume、CAS 或完整 drift detection；不得宣稱 `hybrid-full`，也不得把不可觀測項目算成通過。
- system、developer、safety 與 host 限制永遠優先。SKILL 同意不等於安裝、寫入、部署、傳訊或 production access 授權；R2/R3 行動由 Claude Code 的 permission mode、approval 與 sandbox 控制。

## 參考資料

需要時才讀：

- 套用、建立或說明自訂 Skill Tree：[Personal Routing Profiles](references/personal-routing-profiles.md)
- 選擇或同意規則有疑問：[routing protocol](references/routing-protocol.md)
- Native Goal 與 Work Item：[Goal protocol](references/goal-protocol.md)
- 評測與證據：[evaluation boundary](references/evaluation-boundary.md)
