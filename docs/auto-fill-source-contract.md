# Source contract: `自動填表`

**Role:** `PRODUCTION_SOURCE_CANDIDATE` — sole production input for Python.  
**Evidence:** headers only from `docs/source-xlsx-inventory.md` sheet `自動填表` (captured 2026-08-31). Workbook was **not** reopened for this document.  
**Header row:** 1  
**Columns:** A–BJ (62), no blank header names, no duplicate header names.  
**Workbook metadata (not row values):** `max_row=10`, `max_column=62`. Metadata is **not** a count of eligible records.

Every **field mapping to DH `Ans*` is `UNVERIFIED`**. Do not compile a DH payload and do not submit.

Upstream Google Form dump `表單回覆 1` is **not** this contract. Python must not read it in production.

## Production reader rules

- Read **only** tab `自動填表`.
- Do not process blank or incomplete **source** rows (BJ blank is allowed).
- Do not process rows already SUCCESS (BI+BJ written and verified).
- Permanent identifier is **C**, not worksheet row number.
- Never overwrite cells that contain formulas (formula presence: UNRESOLVED; requires a later structural check, not data-row dump).
- No submission while any used mapping is `UNVERIFIED`.
- `DRY_RUN=true`, `ALLOW_SUBMISSION=false`.
- Writeback only after destination tab/columns are explicitly confirmed.

## Known headers (62)

| Col | Header | DH mapping | Notes |
|---|---|---|---|
| A | 時間戳記 | UNVERIFIED | Possible source timestamp; not confirmed as unique id |
| B | 第 2 欄 | UNVERIFIED | Name opaque; do not guess |
| C | 參與者唯一識別碼： | UNVERIFIED mapping to Ans21t | **Confirmed** permanent unique identifier (source) |
| D | 測試及輔導服務(VCT)服務使用者［可選多項］ | UNVERIFIED | Candidate multi-select → `Ans27_*` |
| E | 測試及輔導服務 (VCT) 場地 | UNVERIFIED | Candidate → `Ans28_*` |
| F | 1.試說出一些可透過共用注射針具而傳播的疾病：［可選多項］ | UNVERIFIED | Candidate → `Ans1_*` (PWID skip) |
| G | 2.以下句子，你認為是否正確? [a. 感染愛滋病病毒的人能從外表看出來] | UNVERIFIED | Candidate → `Ans2a_*` |
| H | 2.以下句子，你認為是否正確? [b. 與愛滋病病毒感染者同枱吃飯會感染愛滋病] | UNVERIFIED | Candidate → `Ans2b_*` |
| I | 2.以下句子，你認為是否正確? [c. 只與單一性伴侶發生性關係，而其沒有感染愛滋病病毒 ，能否降低愛滋病病毒的傳播風險?] | UNVERIFIED | Candidate → `Ans2c_*` |
| J | 2.以下句子，你認為是否正確? [d. 每次進行性行為時都使用安全套，能否降低感染愛滋病毒的風險？] | UNVERIFIED | Candidate → `Ans2d_*` |
| K | 2.以下句子，你認為是否正確? [e. 如果感染了性病，感染愛滋病病毒的機會將會增加] | UNVERIFIED | Candidate → `Ans2e_*` |
| L | 2.以下句子，你認為是否正確? [f. 與愛滋病毒感染者共用注射針具會傳播愛滋病病毒] | UNVERIFIED | Candidate → `Ans2f_*` |
| M | 2.以下句子，你認為是否正確? [g. 現時有口服抗病毒藥物可治癒丙型肝炎病毒感染（即可「斷尾」）] | UNVERIFIED | Candidate → `Ans2g_*` |
| N | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [a. 預防愛滋病的資訊] | UNVERIFIED | Candidate → `Ans3a_*` |
| O | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [b. 免費的安全套] | UNVERIFIED | Candidate → `Ans3b_*` |
| P | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [c. 性病篩查及/或治療] | UNVERIFIED | Candidate → `Ans3c_*` |
| Q | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [d. 情緒支援服務［例如：在政府診所見社工／醫生，或在非政府組織／預防愛滋病機構接受服務］] | UNVERIFIED | Candidate → `Ans3d_*` |
| R | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [e. 「愛滋病病毒暴露前預防藥物」(PrEP)] | UNVERIFIED | Candidate → `Ans3e_*` |
| S | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [f. 「愛滋病病毒暴露後預防藥物」(PEP)] | UNVERIFIED | Candidate → `Ans3f_*` |
| T | 3.過去12個月內，你有沒有在香港接收過以下項目/服務？ [g. 防治乙肝或丙肝的資訊] | UNVERIFIED | Candidate → `Ans3g_*` |
| U | 4.  你有沒有接種以下疫苗？ [a. 乙型肝炎] | UNVERIFIED | Candidate → `Ans4a_*` |
| V | 4.  你有沒有接種以下疫苗？ [b. 甲型肝炎] | UNVERIFIED | Candidate → `Ans4b_*` |
| W | 4.  你有沒有接種以下疫苗？ [c, 猴痘] | UNVERIFIED | Candidate → `Ans4c_*` (MSM/TG skip); punctuation `c,` vs live `c.` UNVERIFIED |
| X | 5a.你會透過愛滋病病毒測試去了解你的愛滋病病毒感染狀況嗎? | UNVERIFIED | Candidate → `Ans5a_*` |
| Y | 5b.最近一次愛滋病病毒測試的時間是？ | UNVERIFIED | Candidate → `Ans5b_*` |
| Z | 5c.最近一次愛滋病病毒測試的地方是？ | UNVERIFIED | Candidate → `Ans5c_*` |
| AA | 5d.你最近一次測試愛滋病病毒的方法是？ | UNVERIFIED | Candidate → `Ans5d_*` |
| AB | 6a.你最近一次測試其他性傳播感染(不包括愛滋病病毒)的時間是? | UNVERIFIED | Candidate → `Ans6a_*` |
| AC | 6b.最近一次測試其他性傳播感染(不包括愛滋病病毒)的地方是？ | UNVERIFIED | Candidate → `Ans6b_*` |
| AD | 6c.你最近一次測試其他性傳播感染(不包括愛滋病病毒)的方法是？ | UNVERIFIED | Candidate → `Ans6c_*` |
| AE | 7a.最近一次丙型肝炎(HCV)測試的時間是？ | UNVERIFIED | Candidate → `Ans7a_*` |
| AF | 7b. 最近一次丙型肝炎(HCV) 測試的地方是？ | UNVERIFIED | Candidate → `Ans7b_*` |
| AG | 8a. 過去6個月內，你曾否與 固定伴侶 進行性行為［包括口交及肛交/ 陰道交  ］時, 會否使用安全套 ? | UNVERIFIED | Candidate → `Ans8a_*`; wording vs live form UNVERIFIED |
| AH | 8b. 過去6個月內，你曾否與 非固定伴侶 進行性行為［包括 : 肛交 / 陰道交］時, 會否使用安全套  ？ | UNVERIFIED | Candidate → `Ans8b_*` |
| AI | 8c. 過去6個月內，你曾否與 性工作者 進行性行為 ［包括陰道交或肛交］時, 會否使用安全套  ？  ？ | UNVERIFIED | Candidate → `Ans8c_*` |
| AJ | 8d. 過去6個月內，你曾否與 性服務顧客 進行性行為 ［包括陰道交或肛交］時, 會否使用安全套  ？  ？ | UNVERIFIED | Candidate → `Ans8d_*` |
| AK | 9a.你有沒有曾經使用過娛樂性藥物／毒品 | UNVERIFIED | Candidate → `Ans9a_*` |
| AL | 9b.過去你使用過以下哪種娛樂性藥物 / 毒品 ［可選多項 ］ | UNVERIFIED | Candidate → `Ans9b_*` |
| AM | 9c.你曾否注射以上任何娛樂性藥物 ／毒品？ | UNVERIFIED | Candidate → `Ans9c_*` |
| AN | 9d.你曾否共用注射針具／針咀？ | UNVERIFIED | Candidate → `Ans9d_*` |
| AO | 9e.過去1個月內，你曾否共用注射針具／針咀？ | UNVERIFIED | Candidate → `Ans9e_*` (partial) |
| AP | 共用針具原因 | UNVERIFIED | Candidate → `Ans9e` reason ticks |
| AQ | 通常會與什麼人共用針筒／針咀？ | UNVERIFIED | Candidate → `Ans9e` partner ticks |
| AR | 每月共用多少次 | UNVERIFIED | Candidate → `Ans9e_8t` / `Ans9e_9t`; split rule UNVERIFIED |
| AS | 10.過去6個月內，你曾否在性行為之前或期間使用過以下哪種娛樂性藥物 / 毒品？ | UNVERIFIED | Candidate → `Ans10_*` |
| AT | 請輸入你的出生月份及日子 [例如：4月30日-->請輸入0430] | UNVERIFIED | Live DH age is `Ans11_*` bands, not MMDD. Mapping UNVERIFIED |
| AU | 請輸入你的手機號碼頭4個數字 | UNVERIFIED | Not live `Ans21t` (participant id is column C). Do not assume PDF AU→Ans21t |
| AV | 年齡 | UNVERIFIED | Candidate → `Ans11_*` |
| AW | 性別 | UNVERIFIED | Candidate → `Ans12_*` (not `Ans27`) |
| AX | 種族 | UNVERIFIED | Candidate → `Ans13_*` |
| AY | 過去6個月在香港最常居住的區域 | UNVERIFIED | Candidate → `Ans14_*` |
| AZ | 教育程度 | UNVERIFIED | Candidate → `Ans15_*` |
| BA | 工作狀況 | UNVERIFIED | Candidate → `Ans16_*` |
| BB | 個人每月平均收入(港幣) | UNVERIFIED | Candidate → `Ans17_*` including `Ans17_2a` |
| BC | HIV | UNVERIFIED | Candidate → `Ans18_*` |
| BD | 梅毒 | UNVERIFIED | Candidate → `Ans19_*` |
| BE | 訪問日期 | UNVERIFIED | Candidate → `Ans22t` YYYY/MM/DD |
| BF | 訪問時間 | UNVERIFIED | Candidate → `Ans23t` HH:mm |
| BG | 訪問員編號 | UNVERIFIED | Candidate → `Ans24t` (numeric 1–999999) |
| BH | 年齡 2 | UNVERIFIED | Extra age column; relation to AV UNVERIFIED |
| BI | 輸入DH網上問卷日期 | output only | **Confirmed** DH submission-date writeback. Blank at stage 1 is normal. Not source input. |
| BJ | Submission Code | output only | **Confirmed** official DH code writeback. Blank at stage 1 is normal. **Exclude from completeness.** Never generate; never use #sub1/UUID. |

Consent `S1_*`, venue other-text, org `Ans20_*`, remarks `Ans26t`, and CAPTCHA have **no** matching header on this tab (UNRESOLVED whether they are constants, another column, or operator-only).

## Confirmed vs remaining gaps

| Decision | Status |
|---|---|
| Unique row identifier | **Confirmed: C** |
| BI | **Confirmed:** DH submission-date output |
| BJ | **Confirmed:** official DH Submission Code output; blank before success is normal |
| BJ in completeness | **Confirmed:** exclude |
| Eligibility besides C / blank BJ | Remaining source-field required-set UNVERIFIED |
| Error / status column on sheet | None; local state machine instead |
| BI/BJ formulas in production Google Sheet | UNRESOLVED (never overwrite formulas) |
| DH code extraction | TECHNICALLY_UNVERIFIED — not implemented |
| Writeback API | Not implemented (prefer batchUpdate BI+BJ) |
