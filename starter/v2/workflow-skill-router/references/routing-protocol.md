# Routing Protocol

SKILL.md 決策規則的完整版本，只在選擇或同意規則有疑問時讀取。

## 範圍

1. 先判斷 Goal relation，再判斷工作規模。一次只能選擇 `single`、`phased`、`managed-goal` 其中一種 envelope。
2. `phased` 保留所有實質階段，並在每個 Phase 重新路由；`managed-goal` 的每個 Work Item 再分成 `single` 或 `phased`。
3. `managed-goal` 是工作組織方式，不代表已有 Native Goal 綁定。

## 選擇

4. 未指定 SKILL 時採 `auto`：先依 `workspace profile > personal profile > built-in` 解析 Personal Routing Profile，再選擇最小必要組合，不為 Router 自己推薦的輔助 SKILL 額外詢問同意。使用者當次明確指定 SKILL 時，Explicit Skill Lock 高於所有 Profile 偏好。
   - 使用者自己說出 SKILL 名稱或 ID 才算指定。任務條件需要某項能力、能力清單列出某個 SKILL、Profile 命中、Router 自己的推薦，或能力目前不可用，都不會把 `auto` 變成 `explicit-locked`。
   - 使用者用代稱指回先前點名的 SKILL，仍算指定。
5. 先以 capability descriptor 的 `description、domains、stages` 判斷語意覆蓋，再以目前決策瓶頸或第一個可執行 Phase 選 Primary。
6. Support 只保留目前 Phase 與 immediate exit gate 不可缺少的能力。只有必須在目前 Phase 結束前實際啟用的能力，才可列入 support_skills。定義、描述或規劃 exit evidence 不等於啟用 verification SKILL；若 Primary 能自行完成目前 Phase 與 exit gate 定義，support_skills 必須為空。
7. 未來 Phase 的能力不得提前列入目前 support_skills。Phase transition 後建立新 route，不沿用或聚合舊 route。
8. `managed-goal` 的 Primary 代表目前 Work Item 的規劃或執行能力。Goal 規劃 Work Item 只選規劃本身需要的能力；未來 Work Item 的 SKILL 只能記在計畫，進入該 Work Item 時重新路由。
9. 除非任務本身是在維護 Router，否則不得以 workflow-skill-router 取代領域 SKILL。
10. `availability` 是 activation gate，不是 semantic selection filter。有已驗證的 capability snapshot 時以它為準，不以名稱或安裝痕跡推定可用。能力不可用時保留 intended SKILL 為 Primary 並標示 unavailable／degraded；fallback 不得改寫 primary_skill 或塞入 support_skills。
11. Profile 只提供 intended route；Runtime Capability Discovery、host hard constraints 與 R2/R3 approval 仍是 activation gate，能力不可用時 fail closed。

## 使用者指定 SKILL 與同意

12. Explicit Skill Lock 與 envelope 正交；`preferred-primary`、`allowed-set`、`required-all` 不得混用。
13. 已指定 SKILL 時採 `explicit-locked`：新增推薦支援前必須取得 scoped consent，範圍是目前 Phase 的具體 support set。
14. `proposal-required` 時，support_skills 必須列出具體提案集合，這些項目在 `approved` 前只是 proposed，不是 activated；`approved` 時保留相同 support_skills；`rejected` 時清空 support_skills。
15. 使用者的回覆只分類成 `approved`、`rejected` 或 `unclear`；`unclear` 維持 pending。`transition_support_consent` 的請求不得帶入新的 primary、support set、envelope 或 Goal relation，最終 route 只能採用回傳值，不可由模型在第二輪重寫。
16. `skill-only-fallback` 只能依上一個 assistant route 做 instruction-level transition，結果是 advisory，不能宣稱 durable consent enforcement 或 CAS。

## 回報

17. 執行前宣告預計使用的 SKILL，完成後列出實際使用的 SKILL 與任何差異原因。
