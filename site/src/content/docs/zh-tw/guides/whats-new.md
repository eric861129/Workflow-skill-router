---
title: v2.2 新功能
description: 規劃更快也更省 token、更會判斷任務規模、分階段工作不必先寫 Profile，以及升級前要確認的事。
---

Workflow Skill Router v2.2.0 執行得更快、規劃時用的 token 更少，也更會判斷一項需求的規模。要填的欄位也變少了：建立計畫只需要寫目標。

## v2.2.1 修補版

- **你說出 Skill 名稱，才算指定。** 任務需要的條件、能力清單、Profile 命中，或某項能力無法使用，都不算指定。指定之後，Router 加入輔助前必須先問你；誤判成指定，就會多問你不需要回答的問題。
- **Windows 拒絕啟動 Python 時，又補上一種會中斷 session 的情況。** 以前 `py` 啟動器本身能執行、但開啟 Python 時被拒絕，server 就會結束。現在 server 會繼續運作，並在下一次使用工具時再試。
- **更新內附的 MCP SDK。** 收到格式錯誤的訊息時，不會再累積一長串驗證錯誤。

工具、已儲存的計畫、Profile 與 Memory 都和 v2.2.0 相同。本頁其餘內容說明的是 v2.2.0。

## 前後比較

| | v2.1.2 | v2.2.0 |
| --- | ---: | ---: |
| 需求判斷出預期的工作型態（150 題未看過的例句） | 44.0% | **82.7%** |
| 實際用 Codex 規劃一次的輸入 token（五次的中位數） | 111,544 | **87,365** |
| 預設列出的工具定義 | 44.0 KB | **13.7 KB** |
| Codex Skill 指令 | 7.2 KB | **4.5 KB** |
| Claude Code Skill 指令 | 8.5 KB | **5.1 KB** |
| agent 走完一個計畫（到通過 gate）要寫的內容 | 1.9 KB | **0.7 KB** |
| 建立計畫 | 8.6 ms | **2.5 ms** |
| 重播計畫 | 21.6 ms | **1.4 ms** |
| 取得下一個工作項目 | 5.0 ms | **0.5 ms** |
| 啟動 MCP server | 638 ms | **508 ms** |

Token 數來自兩個版本各五個 session，用同一個模型規劃同一件分階段工作；[每次的數字都有列出](https://github.com/eric861129/Workflow-skill-router/blob/main/evaluation/v2/host-tokens.md)。時間是在一台 Windows 11 電腦上量的，你的電腦會有不同結果。150 題的標準答案由 AI 撰寫，還沒有人審查過。[語料與方法](https://github.com/eric861129/Workflow-skill-router/blob/main/evaluation/v2/classifier/README.md)都在 repo 裡。

## 使用上的改變

- **更會判斷工作型態。** Router 會找出你真正要求的動作（支援英文與繁體中文），不再只計算關鍵字。它仍使用固定規則，不呼叫任何模型。
- **預設只列出 7 個工具，不是 20 個。** 加入 Memory policy 後，才會出現 8 個 Memory 工具。
- **`plan_work` 只需要目標。** session、policy 與重播欄位會自動補上，每次結果也會附上下一次呼叫需要的資料。
- **分階段工作不必先寫 Profile。** agent 規劃時可以直接列出階段，例如設計、實作、驗證；前一個通過 gate 後才開放下一個。以前必須先有 [Profile](/Workflow-skill-router/zh-tw/concepts/personal-routing-profiles/) 才能執行；有 Profile 時仍優先採用。
- **中斷的工作可以接續。** 重新啟動後，`get_next_work` 會回傳你已經開始的項目。
- **啟動被拒絕時，不會整個 session 都失去 Router。** 作業系統拒絕啟動 Python 時，server 會繼續運作，並在下一次使用工具時再試。

## 升級前請確認

已儲存的計畫、Profile 與 Memory 都不需要轉換。請確認這三個預設值：

| 如果你 | 請這樣做 |
| --- | --- |
| 使用的 client 需要全部 20 個工具 | 在 MCP server 的環境變數設定 `WORKFLOW_SKILL_ROUTER_TOOLS=all` |
| 每次都需要相同的工作模式 | 設定 `requested_work_mode`；同一段文字的自動分類結果可能和以前不同 |
| 在 Profile 用單字的一部分來比對 | 改列完整單字。`ui` 不再命中 “build”；中文關鍵字的比對方式不變 |

安裝或更新請看 [Claude Code](/Workflow-skill-router/zh-tw/guides/install-claude-code/)、[Codex](/Workflow-skill-router/zh-tw/guides/install-plugin/) 或[獨立 Skill](/Workflow-skill-router/zh-tw/guides/install-skill/) 的指南。

## 還沒有證明的事

模型評測只涵蓋路由決策，不能證明 Skill 已實際啟用，也不能證明完成的工作品質更好。Token 比較只包含規劃，不含實際執行；完全沒用到 Router 的 session，兩個版本的花費相同。

[Changelog](https://github.com/eric861129/Workflow-skill-router/blob/main/CHANGELOG.md) 列出所有變更。
