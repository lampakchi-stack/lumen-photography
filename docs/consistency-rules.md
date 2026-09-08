# Consistency rules (`自動填表`)

**Status:** `IMPLEMENTED` (synthetic tests only). Review-only. Does not change answers, reject, submit, or write BI/BJ.

`DRY_RUN=true`. `ALLOW_SUBMISSION=false`. Live Google Sheet stored gender values remain **to be verified read-only later**.

## Canonical values

| Item | Column | Header | Canonical stored text | Evidence |
|---|---|---|---|---|
| VCT user groups | D | `測試及輔導服務(VCT)服務使用者［可選多項］` | `(a) 男男性接觸者 (MSM)` | Observed on sanitized `自動填表` profile |
| Gender | AW | `性別` | header confirmed | Source contract + profile |
| Female | AW | `性別` | `女性` | **`FORM_CONFIRMED_SOURCE_VALUE`** (Google Form). **Not** seen in sanitized `自動填表` sample |

Record identifier: **C**.

Other gender labels that **do not** fire `MSM_GENDER_CONSISTENCY`: `男性`, `跨性別女性［男=>女］`, `跨性別男性［女=>男］`, `其他`.

## Rule `MSM_GENDER_CONSISTENCY`

IF D contains the complete normalized option `(a) 男男性接觸者 (MSM)`  
AND AW exactly equals `女性` (after trim / NFKC / space collapse)  
THEN:

- `status` = `REVIEW_REQUIRED`
- `reason_code` = `MSM_GENDER_CONSISTENCY`
- fields named: VCT header + `性別`
- identifier from C only

This is **not** automatic invalidity.

## Other outcomes

| Input | Result |
|---|---|
| Blank D | No this-rule flag |
| Blank AW | No this-rule flag (AW not confirmed required for a missing-value finding) |
| Nonblank AW not in known gender set | `UNKNOWN_GENDER_VALUE_REVIEW_REQUIRED` (do not guess) |
| MSM + `男性` | No `MSM_GENDER_CONSISTENCY` |
| TG + female-spectrum TG option, no MSM | No this-rule flag |

## Normalization

- NFKC, trim, collapse repeated spaces
- Full MSM option including `(a)`; optional same label without `(a)` normalized **to** canonical
- No loose `MSM` / `男` substring match
- Multi-select split on `(a)`–`(f)` option starts so option **(f)** internal commas are not treated as separators

## Output shape

A finding may contain only: C identifier, status, reason code, field **names**.
