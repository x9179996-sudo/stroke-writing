# 卡點報告（2026-12-12 製作，2026-12-22 併入本專案）

## 這是什麼
「筆畫精靈冒險島」的「卡點報告」功能：記下每位小朋友本週每題答錯幾次、用了幾次提示、練習幾分鐘，給老師和家長看。
資料只存在這台瀏覽器的 localStorage，不錄音、不上傳，也沒有任何網路請求。

## 怎麼開
1. 直接用瀏覽器打開本資料夾的 `index.html`（雙擊即可，不需伺服器）。
2. 右上角點「👤 1號」進家長專區 → 點「📋 卡點報告」。
3. 報告依小朋友加入順序（座號）列出：本週練習分鐘數、最常卡的三題（答錯＋提示次數合計排序）。
4. 「清除紀錄」只清卡點與練習時間，不動星星進度。

報告最上面是「全班最常卡的三題」（所有小朋友的答錯＋提示次數加總排序，並列出幾人卡住）；每個卡住的題目旁附該筆畫的小圖。

## 怎麼算
| 項目 | 何時加一 |
|---|---|
| 答錯 | 小測驗選錯一次；描寫判定未過一次 |
| 提示 | 按「▶ 播放示範動畫」、描寫未過後自動重播示範、小測驗按「🔊 點我再聽一次」 |
| 練習時間 | 在練習或測驗畫面、分頁沒被切走、且 60 秒內有點擊或觸控時，每 15 秒累加 15 秒 |

三項都按週計算，以週一為一週起點；進入新的一週，報告從 0 開始，上週資料仍留在 localStorage（按「清除紀錄」才會清掉）。

關卡開場的固定示範動畫不算提示。

## 原始專案
就是本專案。功能先在副本 `20261212_卡點報告驗證` 完成，2026-12-22 併回，副本已封存於 `_archive\2026\`。

## 改了哪些檔
- `index.html`：唯一改動的程式檔（相對原檔 +約 340 行）。
  - 新增 CSS：`#viewReport`、`.report-*`（報告畫面字級 22–34px）
  - 新增視圖 `viewReport`、家長專區「📋 卡點報告」鈕
  - 預設小朋友由名字改為「1號、2號」，輸入框提示改為「輸入座號，例如 3號」
  - 新增函式：`getKidStuck`、`recordWrong`、`recordHint`、`tickPracticeTimer`、`initActivityTracker`、`renderReport`、`clearStuck` 等
  - 修改函式：`loadState`、`checkUserStroke`、`playDemoAnimation`、`enterStage`、`answerQuiz`、`speakQuizTarget`、`showView`、`addKidProfile`、`importData`、`init`
- 新增 `tools/test_stuck_report.py`：Playwright 驗收腳本
- 新增 `screenshots/report_stuck.png`、`screenshots/report_cleared.png`
- 新增本檔 `README_卡點報告.md`
- 2026-12-12 二次修改（`index.html`）：新增 `#reportClassTop` 區塊與 CSS `.report-class*`、`.report-stuck-thumb`、`.cnt-kids`；`renderReport` 改用 `buildStuckItems`／`stuckListHtml` 產生全班與個人清單，題目旁附 `outlineD` 小圖。驗收腳本加測全班前三排序、小圖數量、停手 60 秒後不計時。
- 2026-12-12 三次修改（`index.html`）：答錯／提示改存 `weekWrong`／`weekHint`（按週）；新增 `bumpWeekCount`，修改 `getKidStuck`、`recordWrong`、`recordHint`、`addKidProfile`、`renderReport`（新增 `weekCounts`）。驗收腳本加測：舊版不分週紀錄不計入、快轉 7 天後全部歸零且上週資料仍在、下週新答錯只算新的；新增截圖 `screenshots/report_next_week.png`。
- `原版改名_待上線\` 留在封存副本，未併入；座號預設名已包含在本專案的 `index.html`。

原 `README.md` 保留原樣（描述的是原專案）。

## 驗收
```powershell
python tools/test_stuck_report.py
```
模擬：1號 在第 1 區小測驗答錯 3 次、重聽 2 次，在 #3「點」按示範 3 次、練習 5 分鐘；新增 3號；2號 在第 2 區答錯 3 次、練習 2 分鐘。之後打開報告、截圖；快轉 7 天確認全部歸零，再讓 2號 答錯 1 次確認只算新的一次；最後按清除。

## 資料結構
`localStorage['stroke-writing-v1'].stuck`：
```json
{ "1號": {
    "weekWrong":   { "2026-12-07": {"1": 2} },
    "weekHint":    { "2026-12-07": {"3": 3} },
    "weekSeconds": { "2026-12-07": 300 } } }
```
外層鍵為該週週一日期，內層鍵為筆畫編號。早先版本不分週的 `wrong`／`hint` 原樣保留，但報告不再讀取。

## 實作方式
先以 `agy -p … --mode accept-edits` 交辦；agy 完成 index.html 修改後在收尾步驟因 headless 權限被拒而中止。Claude Code 審查其改動，補上「開場示範不算提示」，並撰寫驗收腳本與本檔。
