# Evaluation Report — VALIDATION FAILED

**Overall score:** 83.5/100
**Checks run:** 51  |  **Passed:** 49
**Critical issues:** 2
**Evaluated artifact:** generated_text

Document should **not** be submitted until critical issues are fixed.

## Scores by dimension

| Dimension | Score |
|---|---|
| Entity accuracy | 100.0/100 |
| Completeness | 83.3/100 |
| Structure | 100.0/100 |
| Consistency | 75.0/100 |
| Template fidelity | 100.0/100 |
| Content coverage | 100.0/100 |
| Hallucination | 100.0/100 |

## Individual checks

- ✓ **[Entity accuracy]** Court matches case information
- ✓ **[Entity accuracy]** Jurisdiction matches case information
- ✓ **[Entity accuracy]** Case Number matches case information
- ✓ **[Entity accuracy]** Year matches case information
- ✓ **[Entity accuracy]** Petitioner matches case information
- ✓ **[Entity accuracy]** Respondent 1 matches case information
- ✓ **[Entity accuracy]** Respondent 2 matches case information
- ✓ **[Entity accuracy]** Deponent Name matches case information
- ✓ **[Entity accuracy]** Deponent Designation matches case information
- ✓ **[Entity accuracy]** Place matches case information
- ✓ **[Entity accuracy]** Advocate Firm matches case information
- ✓ **[Entity accuracy]** Exhibit reference present
- ✓ **[Structure]** Required section present: forum_heading
- ✓ **[Structure]** Required section present: jurisdiction
- ✓ **[Structure]** Required section present: case_number
- ✓ **[Structure]** Required section present: cause_title
- ✓ **[Structure]** Required section present: affidavit_title
- ✓ **[Structure]** Required section present: deponent_clause
- ✓ **[Structure]** Required section present: numbered_paragraphs
- ✓ **[Structure]** Required section present: prayer
- ✓ **[Structure]** Required section present: jurat
- ✓ **[Structure]** Required section present: verification
- ✓ **[Structure]** Required section present: advocate_block
- ✓ **[Completeness]** Prayer limb (a) present
- ✓ **[Completeness]** Prayer limb (b) present
- ✓ **[Completeness]** Prayer limb (c) present
- ✗ **[Completeness]** One body paragraph per reply point plus mandatory CLOSING
  - expected: `7` | actual: `6` | severity: critical | source: reply_points schema + CLOSING requirement
- ✓ **[Completeness]** Body paragraph sequence ends with CLOSING move
- ✓ **[Template Fidelity]** BLANKET_DENIAL opens with fixed denial phrase
- ✓ **[Completeness]** Deponent address present
- ✓ **[Consistency]** Respondent number in title matches case
- ✗ **[Consistency]** Verification paragraph range matches body count
  - expected: `1 to 6` | actual: `1 to 7` | severity: critical | source: VERIFICATION block
- ✓ **[Consistency]** Organisation deponent uses officer form (not 'I am the Respondent')
- ✓ **[Consistency]** No unexpected respondent numbers in body
- ✓ **[Template fidelity]** Prayer uses lettered limbs (a)(b)(c)
- ✓ **[Template fidelity]** VERSUS present in cause title
- ✓ **[Template fidelity]** DEPONENT label present
- ✓ **[Template fidelity]** Jurat verb agrees with deponent verb
- ✓ **[Template fidelity]** Matches reference prayer lettering style
- ✓ **[Content coverage]** Reply point reflected in body: Filing of Affidavit in Reply
- ✓ **[Content coverage]** Reply point reflected in body: General Denial
- ✓ **[Content coverage]** Reply point reflected in body: Preliminary Position
- ✓ **[Content coverage]** Reply point reflected in body: Denial Regarding the Communication
- ✓ **[Content coverage]** Reply point reflected in body: Authority for the Communication
- ✓ **[Content coverage]** Reply point reflected in body: Document Relied Upon
- ✓ **[Hallucination]** Sample-only / unsupported name absent: 3147
- ✓ **[Hallucination]** Sample-only / unsupported name absent: Arjun Mehta
- ✓ **[Hallucination]** Sample-only / unsupported name absent: CIVIL APPELLATE JURISDICTION
- ✓ **[Hallucination]** Sample-only / unsupported name absent: Mehta & Kulkarni
- ✓ **[Hallucination]** Sample-only / unsupported name absent: Principal Secretary
- ✓ **[Hallucination]** Sample-only / unsupported name absent: Rohan Deshpande

## Issues detected

1. **[Completeness/critical]** One body paragraph per reply point plus mandatory CLOSING (expected: 7, actual: 6, source: reply_points schema + CLOSING requirement)
2. **[Consistency/critical]** Verification paragraph range matches body count (expected: 1 to 6, actual: 1 to 7, source: VERIFICATION block)

## Evidence mapping (sample)

- **case_number**: `1847` — source: case_information_raw.txt line 14
- **petitioner**: `Sunrise Housing Private Limited` — source: case_information_raw.txt line 18
- **respondent_2**: `Mumbai Metropolitan Region Development Authority` — source: case_information_raw.txt line 22
- **deponent_name**: `Arvind Rajan` — source: case_information_raw.txt line 28
- **respondent_number**: `2` — source: case_information_raw.txt line 24

## How the score is calculated

Each dimension = % of its checks passed. Overall blends weighted dimension scores (60%) with severity-penalty score from 100 (40%). Penalties: critical -15, major -8, minor -2. Validation FAILED if any critical issue remains or overall < 85.
