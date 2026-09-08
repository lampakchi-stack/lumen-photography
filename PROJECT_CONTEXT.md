# DH VCTA Google Sheets Apps Script 專案說明

> 本文件描述 **Google Sheets 內的 Apps Script**。本倉庫另有本機 Python `dh_vcta` 工具。Python 生產讀取只允許工作表「自動填表」；不要把 Apps Script 對「表單回覆 1」的歷史複製／月報讀取邏輯套用到 Python。不要自動提交 DH 網上問卷，不要自動化 CAPTCHA。

## 1. 專案目的

這個 Google Sheets Apps Script 專案目前包含三個主要功能：

1. 檢查「自動填表」內的異常資料
2. 將「自動填表」資料複製至「表單回覆 1」
3. 按月份產生每月呈交報告

所有程式必須使用繁體中文顯示訊息，並使用香港時區：

```text
Asia/Hong_Kong
```

---

# 2. Apps Script 檔案結構

目前建議使用以下檔案：

```text
AbnormalChecker.gs
ArchiveHistory.gs
MonthlySubmissionReport.gs
Menu.gs（可選）
```

每個檔案的主要用途如下：

| 檔案 | 用途 | 主要函式 |
|---|---|---|
| `AbnormalChecker.gs` | 檢查參與者唯一識別碼及性別相關異常 | `runConsistencyCheck` |
| `ArchiveHistory.gs` | 將「自動填表」複製至「表單回覆 1」 | `copyAutoFillToHistory` |
| `MonthlySubmissionReport.gs` | 產生指定月份的呈交報告 | `runMonthlySubmissionReport` |
| `Menu.gs` | 在 Google Sheet 增加工具選單 | `onOpen` |

---

# 3. Apps Script 全域命名規則

同一個 Apps Script 專案內的所有 `.gs` 檔案會共用同一個全域命名空間。

因此必須遵守以下規則：

- 不要在不同檔案重複宣告 `const CONFIG`
- 每個功能使用不同的設定名稱
- 不要建立重複的函式名稱
- 整個專案最多只保留一個 `onOpen()`

目前的設定名稱如下：

```javascript
CHECKER_CONFIG
ARCHIVE_CONFIG
MONTHLY_REPORT_CONFIG
```

內部輔助函式亦使用不同前綴：

```text
checker...
archive...
monthly...
```

---

# 4. 工作表名稱

程式使用以下工作表：

| 工作表名稱 | 用途 |
|---|---|
| `自動填表` | 新資料及待檢查資料 |
| `表單回覆 1` | 歷史資料及正式紀錄 |
| `異常檢查結果` | 顯示異常檢查結果 |
| `每月呈交報告` | 顯示指定月份的呈交報告 |

工作表名稱必須完全相同，包括空格及數字。

---

# 5. AbnormalChecker.gs

## 5.1 主要函式

```javascript
runConsistencyCheck
```

此函式負責檢查「自動填表」中的異常資料，並將結果寫入：

```text
異常檢查結果
```

## 5.2 參與者唯一識別碼檢查

參與者唯一識別碼位於：

```text
C 欄
```

需要檢查：

1. 參與者唯一識別碼是否空白
2. 同一識別碼是否在「自動填表」重複出現
3. 同一識別碼是否已存在於「表單回覆 1」

如果識別碼在「表單回覆 1」已存在，必須列為問題。

如果識別碼在「自動填表」出現超過一次，亦必須列為問題。

## 5.3 性別問題

性別資料位於：

```text
AW 欄
```

參與者唯一識別碼問題和性別問題必須分成兩個獨立部分顯示：

```text
第一部分：參與者唯一識別碼問題
第二部分：性別問題
```

## 5.4 異常檢查結果顯示要求

必須遵守以下要求：

- 所有內容使用繁體中文
- 不要顯示「來源位置」
- 參與者唯一識別碼問題部分不要提及性別
- 不要在結果中顯示 `D 欄（VCT服務使用者）`
- 如果程式內部需要使用 D 欄判斷，可以內部使用，但不要輸出到結果
- 參與者唯一識別碼問題和性別問題必須分開
- 不要使用簡體中文詞語

例如應使用：

```text
來源
資料
檢查
參與者
識別碼
歷史
設定
欄位
```

不要使用：

```text
来源
数据
检查
参与者
识别码
历史
设置
栏位
```

## 5.5 按鈕函式

Google Sheet 按鈕應指定：

```text
runConsistencyCheck
```

不要加入括號：

```text
runConsistencyCheck()
```

是錯誤的按鈕設定方式。

---

# 6. ArchiveHistory.gs

## 6.1 主要函式

```javascript
copyAutoFillToHistory
```

設定檢查函式：

```javascript
checkArchiveSettings
```

## 6.2 資料流向

來源工作表：

```text
自動填表
```

目標工作表：

```text
表單回覆 1
```

## 6.3 欄位結構

來源工作表目前有：

```text
59 欄，即 A–BG
```

歷史工作表目前有：

```text
62 欄，即 A–BJ
```

寫入規則：

| 欄位 | 處理方式 |
|---|---|
| A–BD | 從「自動填表」複製 |
| BE | 強制等於來源 A 欄時間戳記 |
| BF–BG | 保留來源資料 |
| BH–BJ | 完全不修改 |

不要清除 BF 或 BG。

不要寫入或覆蓋 BH–BJ。

## 6.4 防止重複規則

使用以下組合建立防止重複鍵：

```text
A 欄時間戳記 + C 欄參與者唯一識別碼
```

如果相同組合已存在於「表單回覆 1」，程式不應再次複製。

## 6.5 寫入位置

不要直接依賴整張工作表的：

```javascript
getLastRow()
```

因為其他欄位可能有：

- 公式
- 下拉式選單
- 格式
- 隱藏資料
- BH–BJ 額外內容

應根據歷史表的：

```text
A 欄時間戳記
或
C 欄參與者唯一識別碼
```

尋找最後一筆實際資料。

例如：

```text
最後實際資料在第 825 列
下一筆資料應寫入第 826 列
```

## 6.6 其他要求

- 不清除「自動填表」
- 不刪除歷史資料
- 不覆蓋已有紀錄
- 使用 LockService 防止同時寫入
- 使用香港時區
- 只建立 Google Sheets 紀錄
- 不會建立真正的 Google FormResponse

## 6.7 按鈕函式

按鈕應指定：

```text
copyAutoFillToHistory
```

不要加入括號。

---

# 7. MonthlySubmissionReport.gs

## 7.1 主要函式

選擇月份並產生報告：

```javascript
runMonthlySubmissionReport
```

直接產生目前香港月份報告：

```javascript
runCurrentMonthSubmissionReport
```

檢查設定：

```javascript
checkMonthlyReportSettings
```

## 7.2 報告來源

每月報告只讀取：

```text
表單回覆 1
```

報告寫入：

```text
每月呈交報告
```

不要修改「表單回覆 1」的任何資料。

## 7.3 月份輸入

使用者執行：

```javascript
runMonthlySubmissionReport
```

後，需要輸入月份：

```text
YYYY-MM
```

例如：

```text
2026-07
2026-08
2026-09
```

如果留空，程式使用目前香港月份。

## 7.4 報告上方保留內容

必須保留以下部分：

```text
報告月份
報告期間
資料來源
報告產生時間
本月統計
```

本月統計包括：

```text
本月呈交紀錄
本月參與者人數
缺少參與者唯一識別碼
無法辨識時間戳記
```

## 7.5 本月參與者人數

「本月參與者人數」不是單純按資料列數計算。

必須按：

```text
參與者唯一識別碼
```

去除重複後計算。

空白的參與者唯一識別碼：

- 不計入參與者人數
- 計入「缺少參與者唯一識別碼」

## 7.6 詳細紀錄欄位

詳細紀錄只顯示以下四欄：

| 欄位 | 說明 |
|---|---|
| 來源列號 | 資料在「表單回覆 1」的實際列號 |
| 時間戳記 | 只顯示年月日 |
| 參與者唯一識別碼 | 來源識別碼 |
| Submission Code | 呈交代碼 |

不要顯示：

- Submission Status
- 狀態統計
- Submission Code 分佈統計
- 其他來源欄位說明
- 小時、分鐘或秒數

## 7.7 時間戳記格式

詳細紀錄的時間戳記只顯示：

```text
YYYY-MM-DD
```

例如：

```text
2026-07-02
```

不要顯示：

```text
2026-07-02 14:30:25
```

## 7.8 Submission Code 欄位

程式會先嘗試尋找以下表頭：

```text
Submission Code
Submission Codes
SubmissionCode
呈交代碼
提交代碼
呈交編碼
提交編碼
```

如果找不到，後備使用：

```text
BG 欄，即第 59 欄
```

## 7.9 來源列號格式問題

曾經出現來源列號顯示成：

```text
0:00
```

原因不是來源列號遺失，而是 Google Sheets 將數字套用了時間格式。

來源列號範圍必須明確設定為：

```javascript
.setNumberFormat('0')
```

例如：

```javascript
reportSheet
  .getRange(
    detailStartRow + 1,
    1,
    detailValues.length,
    1
  )
  .setNumberFormat('0')
  .setHorizontalAlignment('center');
```

時間戳記欄設定為文字格式：

```javascript
.setNumberFormat('@')
```

參與者唯一識別碼和 Submission Code 亦建議設定為文字格式，避免：

- 開頭的 `0` 消失
- 長代碼被轉換
- 自動變成日期
- UUID 顯示異常

## 7.10 紀錄數計算

如果來源列號由：

```text
479 至 656
```

而中間沒有缺少紀錄，總數是：

```text
656 - 479 + 1 = 178
```

不是：

```text
656 - 479 = 177
```

因為必須同時計算第 479 列及第 656 列。

實際報告不是使用首尾列號相減，而是計算符合月份的實際紀錄數。

---

# 8. Menu.gs

`Menu.gs` 是可選功能。

作用是在 Google Sheet 上方建立：

```text
DH VCTA 工具
```

選單可以包括：

```text
執行異常檢查
複製至歷史資料
檢查每月報告設定
選擇月份並產生報告
產生本月呈交報告
```

整個專案只能保留一個：

```javascript
function onOpen()
```

如果 `AbnormalChecker.gs` 或 `ArchiveHistory.gs` 已經有 `onOpen()`，應刪除舊的，將所有選單項目合併到 `Menu.gs`。

如果使用者只打算：

- 從 Apps Script 編輯器執行
- 使用工作表按鈕執行

則可以不建立 `Menu.gs`。

---

# 9. 建議執行順序

## 9.1 異常檢查

```text
runConsistencyCheck
```

## 9.2 複製歷史資料

先執行：

```text
checkArchiveSettings
```

確認正常後執行：

```text
copyAutoFillToHistory
```

## 9.3 每月報告

先執行：

```text
checkMonthlyReportSettings
```

確認找到以下欄位：

- 時間戳記
- 參與者唯一識別碼
- Submission Code

然後執行：

```text
runMonthlySubmissionReport
```

---

# 10. 按鈕設定

Google Sheet 按鈕指定函式時，不要加入括號。

正確：

```text
runConsistencyCheck
copyAutoFillToHistory
runMonthlySubmissionReport
runCurrentMonthSubmissionReport
```

錯誤：

```text
runConsistencyCheck()
copyAutoFillToHistory()
runMonthlySubmissionReport()
runCurrentMonthSubmissionReport()
```

---

# 11. 已知舊錯誤

## 11.1 myFunction 已遭刪除

曾經出現：

```text
曾嘗試執行 myFunction，但此函式已遭刪除
```

原因可能是：

- 按鈕仍然指定 `myFunction`
- 舊觸發條件仍然執行 `myFunction`
- Apps Script 函式選擇器仍然選擇舊函式

應改成真正的函式名稱。

## 11.2 COLUMN_COUNT_MISMATCH

曾經出現：

```text
COLUMN_COUNT_MISMATCH|59|62
```

原因是：

- 「自動填表」有 59 欄
- 「表單回覆 1」有 62 欄

目前規則已調整為：

- 允許歷史表有額外欄位
- 只寫入 A–BG
- BH–BJ 不修改

## 11.3 來源列號顯示成 0:00

原因是儲存格套用了時間格式。

修正方式：

```javascript
.setNumberFormat('0')
```

不要更改來源列號的計算邏輯。

---

# 12. 未來修改時的重要限制

其他 AI 修改程式前必須遵守：

1. 不要把三個主要功能合併成一個巨大函式
2. 不要更改工作表名稱，除非使用者明確要求
3. 不要清除「自動填表」
4. 不要覆蓋「表單回覆 1」已有資料
5. 不要修改 BH–BJ
6. BE 必須等於 A 欄時間戳記
7. BF–BG 必須保留來源資料
8. 所有使用者介面文字必須使用繁體中文
9. 必須使用 `Asia/Hong_Kong`
10. 參與者唯一識別碼應視為文字
11. Submission Code 應視為文字
12. 每月報告時間戳記只顯示年月日
13. 每月報告來源列號必須使用整數格式
14. 整個專案只保留一個 `onOpen()`
15. 不要建立重複的全域常數或函式名稱
16. 修改其中一個功能時，不要無故改動另外兩個功能
17. 提供完整程式前，必須確認沒有遺漏輔助函式

---

# 13. 目前最重要的主函式

```javascript
runConsistencyCheck
copyAutoFillToHistory
runMonthlySubmissionReport
runCurrentMonthSubmissionReport
checkArchiveSettings
checkMonthlyReportSettings
```

---

# 14. 給其他 AI 的指示

在修改此專案前：

1. 先確認要修改哪一個 `.gs` 檔案
2. 不要將修改錯誤地套用到其他功能
3. 檢查是否有重複的全域函式或常數
4. 保持所有顯示文字為繁體中文
5. 如要提供完整程式，應清楚說明要取代哪個檔案
6. 不要假設來源列號首尾相減就是紀錄數
7. 不要把數字格式誤設為時間格式
8. 不要將參與者唯一識別碼或 Submission Code 轉成數字
9. 所有日期及完成時間必須按香港時區處理
10. 如果需求不清楚，先說明假設，不要直接破壞現有邏輯
