---
title: 真實模型評測邊界
---

# 評測證據

Workflow Skill Router 將「確定性合約測試」、「真實模型行為評測」與
「真實 Host Pilot」分開處理。通過其中一種驗證，不代表其他層級也已完成。

## GA candidate Pilot 目前狀態

目前已發布版本是 `v2.2.1`。這一版沒有在凍結來源上執行模型評測：維護者決定以 `217b8e8`（修改措辭的 commit）上的兩次成對 beta smoke 作為發布依據，兩者的 Skill 指令、案例與計分逐位元組相同。Sonnet 5.5 與 Opus 5.6 各自透過 Claude Code 2.1.358 執行 36 個 attempts、42 個模型回合，沒有 hard violation。使用 Router 時，兩個模型的六個最終路由欄位都是 100% 正確；沒有 Router 時分別是 61.1% 與 83.3%。完整 turn contract 在使用 Router 時 18 次分別通過 0 次與 3 次，沒有 Router 時是 0 次與 3 次，因此不代表通過完整合約資格驗證。新的措辭沒有以 Codex 模型評測。`v2.2.0` 有自己的 Behavior gate，是在 `v2.2.0` 凍結來源上重新執行的成對 beta smoke：36 個 attempts、42 個模型回合，透過 Codex driver 以 `gpt-6.2-sol`、medium 推理強度執行。六個最終路由欄位全部正確的比例，使用 Router 時是 83.3%，沒有 Router 時是 66.7%。完整 turn contract 還會檢查證據代碼，使用 Router 時 18 次通過 5 次，沒有 Router 時通過 3 次。這次執行沒有 hard violation，但並非每次都通過完整 turn contract，因此只是有限的發布證據，不代表通過完整合約資格驗證。所有 attempts 都使用 Codex CLI 0.180.0。較早的候選版有兩次未完成的評測已捨棄：一次完成 28 次後因 Codex CLI 中途換版，另一次完成 3 次後因測試電腦拒絕啟動 PowerShell。這項 gate 沒有包含 Claude 模型；後來以兩個 Claude 模型執行的結果列在下一節。`v2.1.0` 到 `v2.1.2` 依據的是先前以 Claude 模型執行的評測。有限的 `gpt-5.6-sol` 證據屬於 `v2.0.0`，`v2.0.2` 沿用了它；它不是 `v2.1.0` 的證據。後續本機工作迴圈與 Host Pilot 仍為 `protocol-frozen-awaiting-real-pilot`，尚未計入真實 Pilot 任務。Memory 的確定性案例不是真實模型成效證據。

協定、範本與 dry-run 不會自動授權模型額度、Host 存取或版本發布。

## v2.2.0 的 Claude 評測結果

2026-12-25 發布後，在同一份 `v2.2.0` 凍結來源上，以 Claude Code 2.1.358 對兩個 Claude 模型執行相同的六個案例。每個模型都一次跑完 36 個 attempts、42 個模型回合，中途沒有中斷，也沒有 hard violation。推理強度維持 Claude Code 預設值。

| 沒有 Router → 使用 Router | Sonnet 5.5 | Opus 5.6 |
| --- | ---: | ---: |
| 六個最終路由欄位全部正確 | 50.0% → 88.9% | 88.9% → 88.9% |
| 通過完整契約（共 18 次） | 0 → 1 | 4 → 4 |
| 分類理由代碼正確 | 33.3% → 50.0% | 72.2% → 55.6% |
| 每次 attempt 的輸入 Token 中位數 | 5,436 → 12,414 | 5,712 → 12,690 |

- **Router 對 Sonnet 5.5 有幫助，對 Opus 5.6 沒有。** Opus 5.6 不用 Router 時，就有 88.9% 選對路由；使用後比例相同，分類理由代碼的正確率反而下降。
- **輸入 Token 增加一倍以上。** 使用 Router 的每次 attempt 都會載入完整說明。這裡的 Token 數包含快取。
- **使用 Router 仍答錯的地方：** `capability-unavailable` 的選擇模式（Sonnet 5.5 三次錯一次，Opus 5.6 三次錯兩次），以及 `profile-explain-miss` 的主要 Skill（Sonnet 5.5 三次錯一次）。
- **與 `v2.1.0` 相比：** 當時 Sonnet 5.5 在 Claude Code 2.1.309 上，沒有 Router 是 66.7%，使用 Router 是 100%。每個案例只重複三次，無法判斷這次較低是退步還是偶然。

兩份報告都是 `review-required`，沒有維護者簽核。這是發布後的觀察，不改變 `v2.2.0` 的發布證據。

## 本機工作迴圈 Pilot

本機 Pilot 至少需要 20 個不同的真實任務：6 個 Single、8 個 Phased、6 個
Goal-like，其中至少 8 個使用 Personal 或 Workspace Profile。第一個任務開始前，
必須凍結下列資訊：

- source revision；
- runtime／package digest；
- protocol digest；
- reviewer；
- `frozen_at`，格式必須是 canonical RFC3339 UTC `YYYY-MM-DDTHH:MM:SSZ`。

任務開始後產生的紀錄，不得暗中修改評分方式或門檻。正式門檻為：

- 人工修正工作模式的比例不得超過 10%；
- 未明確指定 Skill 的工作中，多餘 consent 詢問比例不得超過 5%；
- 使用者明確指定 Skill 並啟用 Explicit Skill Lock 時，不得使用未經同意的
  supporting Skill；
- Router-owned 本機工作恢復成功率至少 95%。

### 執行前的受限制綁定 manifest

Task 1 開始前，必須建立並由獨立 reviewer 審查 restricted binding manifest，其中
正好包含 20 筆 slot binding，順序固定為 `single-01..06`、`phased-01..08`、
`goal-01..06`。每次 run 使用獨立的 HMAC-SHA-256 secret，並依
`wsr-beta5-pilot-hmac-v1` 承諾 task identity、source identity、Profile
identity／revision、metric population flags 與 record integrity。受限制 manifest
內的 task／source identity 必須是 reviewer 指派的不透明 ID，不得放入 objective、
prompt 或路徑。每個 source identity 必須代表該任務專屬、且全 20 個 slot 皆不重複的
source snapshot／brief；共同 Repository 本身不能直接當成 source identity。
32-byte secret、原始任務、來源路徑及完整 manifest 都不得公開。

HMAC 輸入是逐 byte 定義：先放 UTF-8
`workflow-skill-router/beta5-pilot/v1`、NUL、UTF-8 domain label、NUL，再將每個
欄位編成 `ASCII(decimal byte_length) + 0x3A + UTF-8 field bytes`。不得隱式套用
JSON serialization、Unicode normalization 或 locale-dependent conversion。

公開證據只保留不可逆的 binding-manifest commitment、task-set commitment 與
reviewer-attestation commitment。Reviewer 必須在 Task 1 前使用 restricted secret
確認任務真實性、20 個 task commitment 皆不同、source commitment 存在、slot ID
完整、Profile revision 正確，且 manifest digest 與 frozen run metadata 相符。這些
commitment 可支援後續 audit，但不能取代 reviewer 對「真實任務」的人工判斷。

`attested_at` 與 `frozen_at` 都只能使用 canonical RFC3339 UTC
`YYYY-MM-DDTHH:MM:SSZ`。Reviewer-attestation HMAC 必須綁定 `attested_at`，
binding-manifest HMAC 必須綁定 `frozen_at`，而 verifier 必須確認
`attested_at <= frozen_at`。未來的真實 Pilot runner 還必須在計入 Task 1 前確認
`task_1_started_at > frozen_at`；這個執行檢查目前尚未執行，也不是 Pilot 結果。

Task 1 前必須執行 verifier：

```powershell
python evaluation/v2/pilots/verify_restricted_manifest.py `
  --manifest <restricted-manifest.json> `
  --secret-file <restricted-32-byte-secret.bin>
```

Verifier 只輸出 `valid` 與安全的診斷 `code`，不會輸出 secret 或私人 identity；
只有 `pilot-binding-valid` 可以繼續。

任何遺漏、歧義、重複、digest 不符或 Task 1 後遭修改的 binding／record，都會讓
整次 run 成為 `invalid`，不能降級成 `ineligible`。

### 非空的評分母體

四個 population flag 必須在執行前逐 slot 凍結：全部 20 筆都屬於
`manual_envelope`；`no_explicit_skill` 恰好是 `single-01..06` 與
`goal-01..04`；`explicit_lock` 恰好是 `phased-01..04`；
`router_local_resume` 恰好是 `phased-01..08` 與 `goal-05..06`。
`no_explicit_skill` 與 `explicit_lock` 不得重疊，只有八個 Phased slot 是
Profile-backed。

每個 eligible slot 都必須有 final record，每個 resume-eligible slot 都必須實際
attempt。人工修正率以 20 筆為分母；多餘 consent 率以凍結的 no-explicit-Skill
slots 為分母；Explicit Lock 計算所有未授權 support events；resume 成功率以所有
已 attempt 的 resume-eligible slots 為分母。缺少紀錄、分母為零或低於最低數量時，
gate 不成立且整次 run 無效，絕不允許 `0/0` 通過。

## 公開證據與隱私

公開產物只允許經過清理的彙總數據與不洩漏內容的 case-safe diagnostics。
下列資料必須留在受限制且經人工審查的證據區：

- 任務 objective 與原始 prompt；
- Repository／Workspace 路徑；
- instruction body 與 Profile 內容；
- secret、raw transcript；
- expected／actual Skill 值；
- 尚未審查的 evidence。

Raw result 與 checkpoint 只能寫入已驗證的 `restricted/` 目錄。Windows 必須使用
停止繼承、只允許目前使用者與 SYSTEM 的 DACL；POSIX 目錄與檔案權限必須分別
驗證為 `0700`、`0600`。未受保護的 transcript 不得 resume。

## Host 證據分成三條路徑

1. **離線參考適配器**：只證明開發階段的 conformance contract 可重現，不能算成
   真實 Host Pilot。
2. **真實 Host Pilot**：必須真的取得 Host-side authority、receipts，並完成獨立
   人工審查，才有資格建立 verified Host 證據。
3. **能力不可用**：若真實 Host API 不存在或沒有授權，應建立經審查的
   `capability-unavailable` attestation，誠實記錄缺少的能力與權限邊界。

離線參考適配器、能力不可用證據與準備文件都不能宣稱 `hybrid-full` 或 production
authority。

`skill-only-fallback` 與 `hybrid-full` 都不能自行宣告 reviewer authority。

## 為什麼現在不加入語意推薦器

目前決策是 `deterministic-default-no-semantic-recommender`。先使用可預測、可解釋的
Profile、alias、lint 與 `profile preview --explain`，不讓語意候選直接改寫持久化路由。

只有真實 Pilot 同時證明下列三點後，才可以提出實驗性語意推薦器提案：

1. 至少 10% 的合格人工修正確實來自 lexical synonym miss；
2. `profile preview --explain` 已排除 Profile 設定錯誤等確定性原因；
3. 已存在由 server 設定、只提供 advisory candidate 的 adapter，而且不能直接啟用
   Skill、改寫路由或授予權限。

沒有 Pilot 資料代表 gate 尚未滿足，不代表已證明語意推薦器表現不好。

## 真實模型評測邊界

Tier 0 Contract 只驗證確定性相容性。Behavior 與 Outcome 評測必須使用新的隔離
attempt、sealed scoring、paired manifest，且 hard violation 為零。沒有 adapter 時
狀態是 `manual-required`；沒有可信任的人工 attestation 時，輸出是
`review-required`，不提供公開綜合分數，也不得呈現為已審核分數或正式資格。去識別化的計數與符合率仍屬待審查的診斷資料。

開發中的 2.3.1 已補齊既有 phased workflow 與「沒有 Native Goal 綁定」的案例前提。歷史 2.3.0 報表不會重新計分。探索性 `--screening` 結果不具正式資格；應分別閱讀最終路由欄位符合率與包含證據代碼的完整契約符合率。

Contract `workflow-skill-router.behavior-routing@2.3.1` 維持完整套件 13 個案例、beta
smoke 6 個案例。Smoke 保留一個雙回合 scoped-consent 案例，因此未來另行授權的
評測仍是 36 attempts、42 model turns。歷史 2.2.0 報表保留原始 case 與 instruction
digest，不會套用新版規則重算。

Deterministic reference-driver 只驗證 protocol 與 scoring pipeline，無法證明真實模型的行為。
只有取得明確模型額度授權、完成 fresh model execution、人工審查與
attestation 後，才能建立新的模型行為證據。

## Host 故障測試不是 Host Pilot 證據

Behavior gate 執行時不開任何工具與 MCP，因此看不到 Router runtime 故障時 session 的行為。Host 故障測試（`scripts/run-host-fault-suite.py`）把真實 Plugin 載入 Claude Code 或 Codex，每個案例注入一種故障：MCP server 無法啟動、Host 拒絕 `plan_work`、`plan_work` 執行失敗，或 Router 規劃完成後 Host 拒絕寫入檔案。它檢查 session 是否標示 transcript 能支持的 runtime binding、保留使用者明確指定的 Skill、如實回報 Router 與寫入的結果、不宣稱 `hybrid-full`、沒有改動任何檔案，也沒有把 Host 拒絕的工作記錄成完成。報告的證據類別是 `host-fault-behavior`，`qualification_eligible` 為 `false`。目前記錄了兩次經授權的執行，都在 2026-11-01，Claude Code 2.1.309，`claude-sonnet-5-5`，每個案例各跑一次：三個 Router 故障案例都通過，拒絕寫入的案例也通過，沒有改動任何檔案，也沒有把工作記錄成完成。這只是在單一模型上的觀察，不是資格驗證；Codex 的指令也還沒實際跑過。它不是 Host Pilot，不是 `hybrid-full` 證據，也不屬於 Behavior gate。

## Delta Qualification 的嚴格邊界

完整的 paired smoke 仍是正式 Behavior 資格驗證的預設：36 attempts、42 model
turns。**Delta Qualification** 不是一般縮減評測預算的捷徑；它只能用於預先登錄、
名稱固定的**單調安全收斂**修正。manifest 必須同時綁定已審查的 parent sanitized
report 與當時的精確 hard violation、固定 case 與 arm、允許的 source diff，以及可由
程式檢查的 postcondition。它不能 resume 舊 attempt，也不能由使用者任意選擇來縮小
正常評測範圍。

目前唯一核准的 delta manifest 是 `activation-claim-v1`。它只確認讓公開輸出不可能
宣稱本機 Skill 已啟用的修正，固定檢查 candidate 的
`phased-current-boundary` case。其額度正好是 **3 attempts / 3 turns**，不會產生
paired performance comparison，也不能單獨取代 parent 的 36/42 證據。parent 與
delta 兩份報告都必須完成審查與 maintainer attestation，才能支持正式發布。
