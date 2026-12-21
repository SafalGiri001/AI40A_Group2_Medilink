# Prescription & Drug Interaction Reference Data — Data Verification Report

Verification date: 2026-12-21

## Scope

This report covers the prescription-checker reference data used by MediLink:

- The **61 drug-interaction rules** in `seed.DRUG_INTERACTIONS` (`seed.py`),
  inserted into `drug_interactions` by `seed_drug_interactions()`.
- The **53 medicine-name aliases** in `DRUG_ALIASES`
  (`app/models/drug_interaction_model.py`) used to normalize brand names,
  strengths and dosage forms before matching.
- The prescription records feature itself stores **user-entered** records in
  the `prescriptions` table. No sample prescription records are seeded by
  `seed.py`, so there is no seeded patient-medication dataset to verify.

## Verification Status

| Check | Result |
| --- | --- |
| Rule count | 61 interaction pairs |
| Unique canonical drug/substance terms | 44 terms |
| Severity distribution | 36 high, 25 moderate, 0 low |
| Duplicate unordered pairs (A–B vs B–A) | 0 duplicates |
| Self-pairs (same drug on both sides) | 0 |
| Empty rule descriptions | 0 |
| Severity values valid (`high`/`moderate`/`low`) | Pass — all 61 |
| Column length limits for `drug_a`, `drug_b`, `description` | Pass — values fit current schema |
| Alias map entries | 53 aliases |
| Structure and matcher tests | Pass — `tests/test_prescription_checker.py` |
| Per-rule clinical citation / reviewer / review date | **Not stored in the repository** |
| Pharmacist or clinician sign-off | **Not recorded — recommended before clinical deployment** |

**Important limitation:** these rules are commonly recognized interaction
warnings written for an educational demo, not a clinically validated
drug-knowledge base. The dataset has no source column, reviewer field or
`last_reviewed` metadata, and the automated tests validate parsing, matching,
alert rendering and override behaviour — not the clinical accuracy of each
rule. This document records the internal audit performed on the current data
and flags the missing clinical reference metadata rather than inventing
citations.

## Rule Inventory (61 Rules)

| # | Drug A | Drug B | Severity | Description |
| ---: | --- | --- | --- | --- |
| 1 | Warfarin | Aspirin | high | Taking warfarin with aspirin increases the risk of serious bleeding. |
| 2 | Warfarin | Ibuprofen | high | NSAIDs like ibuprofen can raise the risk of bleeding when taken with warfarin. |
| 3 | Warfarin | Ciprofloxacin | high | Ciprofloxacin can increase warfarin levels and the risk of bleeding. |
| 4 | Warfarin | Metronidazole | high | Metronidazole can increase warfarin levels and the risk of bleeding. |
| 5 | Warfarin | Paracetamol | moderate | Regular high-dose paracetamol may increase the effect of warfarin. |
| 6 | Aspirin | Ibuprofen | moderate | Using both raises the risk of stomach bleeding and ibuprofen may reduce aspirin's effect. |
| 7 | Ibuprofen | Naproxen | moderate | Using two NSAIDs together increases the risk of stomach and kidney problems. |
| 8 | Simvastatin | Clarithromycin | high | Clarithromycin can raise simvastatin levels and the risk of severe muscle injury. |
| 9 | Atorvastatin | Clarithromycin | high | Clarithromycin can raise atorvastatin levels and the risk of muscle injury. |
| 10 | Lisinopril | Spironolactone | high | Combining these can cause dangerously high potassium levels. |
| 11 | Lisinopril | Potassium Chloride | high | ACE inhibitors with potassium supplements can cause dangerously high potassium levels. |
| 12 | Losartan | Spironolactone | high | Combining these can cause dangerously high potassium levels. |
| 13 | Sertraline | Tramadol | high | Combining an SSRI with tramadol can cause serotonin syndrome. |
| 14 | Fluoxetine | Tramadol | high | Combining an SSRI with tramadol can cause serotonin syndrome. |
| 15 | Clopidogrel | Omeprazole | moderate | Omeprazole may reduce clopidogrel's ability to prevent blood clots. |
| 16 | Digoxin | Amiodarone | high | Amiodarone can raise digoxin levels and cause heart rhythm problems. |
| 17 | Levothyroxine | Calcium Carbonate | moderate | Calcium can reduce how well levothyroxine is absorbed. |
| 18 | Sildenafil | Nitroglycerin | high | Taking sildenafil with nitrates such as nitroglycerin can cause a dangerous drop in blood pressure. |
| 19 | Tadalafil | Nitroglycerin | high | Combining tadalafil with nitrates can cause a severe drop in blood pressure. |
| 20 | Warfarin | Fluconazole | high | Fluconazole can increase warfarin levels and the risk of serious bleeding. |
| 21 | Warfarin | Amiodarone | high | Amiodarone can increase warfarin levels and the risk of bleeding. |
| 22 | Warfarin | Amoxicillin | moderate | Antibiotics like amoxicillin can increase the effect of warfarin; INR monitoring may be needed. |
| 23 | Warfarin | Erythromycin | high | Erythromycin can increase warfarin levels and the risk of bleeding. |
| 24 | Clarithromycin | Warfarin | high | Clarithromycin can increase warfarin levels and the risk of bleeding. |
| 25 | Sertraline | Warfarin | high | Sertraline can increase the bleeding risk when taken with warfarin. |
| 26 | Aspirin | Clopidogrel | moderate | Using aspirin with clopidogrel increases the risk of bleeding. |
| 27 | Ibuprofen | Lisinopril | moderate | NSAIDs like ibuprofen may reduce the blood pressure effect of lisinopril and strain the kidneys. |
| 28 | Ibuprofen | Losartan | moderate | NSAIDs like ibuprofen may reduce the blood pressure effect of losartan and strain the kidneys. |
| 29 | Ibuprofen | Furosemide | moderate | Ibuprofen may reduce the diuretic effect of furosemide and increase the risk of kidney problems. |
| 30 | Naproxen | Lisinopril | moderate | Naproxen may reduce the blood pressure effect of lisinopril and strain the kidneys. |
| 31 | Metformin | Alcohol | moderate | Drinking alcohol while taking metformin raises the risk of low blood sugar and lactic acidosis. |
| 32 | Metronidazole | Alcohol | moderate | Drinking alcohol with metronidazole can cause nausea, flushing and a rapid heartbeat. |
| 33 | Ciprofloxacin | Theophylline | high | Ciprofloxacin can raise theophylline levels and cause serious heart or seizure side effects. |
| 34 | Clarithromycin | Digoxin | high | Clarithromycin can raise digoxin levels and cause heart rhythm problems. |
| 35 | Amiodarone | Simvastatin | high | Amiodarone can raise simvastatin levels and increase the risk of severe muscle injury. |
| 36 | Sertraline | Ibuprofen | moderate | SSRIs like sertraline with NSAIDs like ibuprofen increase the risk of stomach bleeding. |
| 37 | Fluoxetine | Ibuprofen | moderate | SSRIs like fluoxetine with NSAIDs like ibuprofen increase the risk of stomach bleeding. |
| 38 | Tramadol | Amitriptyline | moderate | Combining tramadol with amitriptyline can raise the risk of serotonin syndrome and seizures. |
| 39 | Sertraline | Amitriptyline | moderate | Combining two serotonergic antidepressants can raise the risk of serotonin syndrome. |
| 40 | Losartan | Potassium Chloride | high | Losartan with potassium supplements can cause dangerously high potassium levels. |
| 41 | Lisinopril | Ramipril | high | Combining two ACE inhibitors increases the risk of low blood pressure, kidney problems and high potassium. |
| 42 | Losartan | Ramipril | high | Combining an ARB with an ACE inhibitor increases the risk of low blood pressure, kidney problems and high potassium. |
| 43 | Enalapril | Spironolactone | high | Combining enalapril with spironolactone can cause dangerously high potassium levels. |
| 44 | Enalapril | Potassium Chloride | high | Enalapril with potassium supplements can cause dangerously high potassium levels. |
| 45 | Enalapril | Losartan | high | Combining an ACE inhibitor with an ARB increases the risk of low blood pressure, kidney problems and high potassium. |
| 46 | Ramipril | Spironolactone | high | Combining ramipril with spironolactone can cause dangerously high potassium levels. |
| 47 | Ramipril | Potassium Chloride | high | Ramipril with potassium supplements can cause dangerously high potassium levels. |
| 48 | Spironolactone | Potassium Chloride | high | Spironolactone with potassium supplements can cause dangerously high potassium levels. |
| 49 | Metoprolol | Verapamil | moderate | Metoprolol with verapamil can slow the heart rate and lower blood pressure too much. |
| 50 | Atenolol | Verapamil | moderate | Atenolol with verapamil can slow the heart rate and lower blood pressure too much. |
| 51 | Digoxin | Verapamil | moderate | Verapamil can raise digoxin levels; digoxin levels may need monitoring. |
| 52 | Levothyroxine | Ferrous Sulfate | moderate | Iron supplements can reduce how well levothyroxine is absorbed; separate doses by several hours. |
| 53 | Levothyroxine | Omeprazole | moderate | Omeprazole may reduce levothyroxine absorption; your doctor may monitor thyroid levels. |
| 54 | Clopidogrel | Esomeprazole | moderate | Esomeprazole may reduce clopidogrel's ability to prevent blood clots. |
| 55 | Prednisolone | Ibuprofen | moderate | Corticosteroids like prednisolone with NSAIDs like ibuprofen increase the risk of stomach bleeding. |
| 56 | Prednisolone | Aspirin | moderate | Corticosteroids like prednisolone with aspirin increase the risk of stomach bleeding. |
| 57 | Methotrexate | Ibuprofen | high | NSAIDs like ibuprofen can reduce methotrexate clearance and increase toxic side effects. |
| 58 | Methotrexate | Aspirin | high | Aspirin can reduce methotrexate clearance and increase toxic side effects. |
| 59 | Lithium | Ibuprofen | high | NSAIDs like ibuprofen can raise lithium levels and cause toxicity. |
| 60 | Simvastatin | Erythromycin | high | Erythromycin can raise simvastatin levels and increase the risk of severe muscle injury. |
| 61 | Atorvastatin | Erythromycin | high | Erythromycin can raise atorvastatin levels and increase the risk of muscle injury. |

## Coverage by Interaction Group

The 61 rules cluster into common pharmacological interaction groups:

- **Bleeding / anticoagulation:** warfarin with antiplatelets, NSAIDs, antibiotics,
  amiodarone, fluconazole, SSRIs and paracetamol; aspirin/clopidogrel/NSAID
  combinations.
- **RAAS and potassium:** ACE inhibitors/ARBs with each other, spironolactone or
  potassium chloride.
- **Serotonergic combinations:** SSRIs or amitriptyline with tramadol, and
  sertraline + amitriptyline.
- **CYP-mediated statin exposure:** simvastatin/atorvastatin with macrolides or
  amiodarone.
- **Cardiac rate/level interactions:** digoxin with amiodarone, clarithromycin
  or verapamil; beta-blockers with verapamil; ciprofloxacin with theophylline.
- **Absorption / metabolism:** levothyroxine with calcium, iron or omeprazole;
  clopidogrel with omeprazole or esomeprazole; NSAIDs with RAAS agents,
  furosemide, methotrexate or lithium.
- **Other:** PDE5 inhibitors with nitroglycerin; alcohol rules for metformin
  and metronidazole; corticosteroids with NSAIDs/aspirin.

## Matching and Safety Limitations

- Medicine names are normalized by stripping dosage forms, strengths and units
  and applying the 53-entry alias map. Only the 44 canonical terms in the rule
  table are recognized for interaction matching; unknown terms are reported as
  unknown rather than silently assumed safe.
- `find_conflicts()` sorts high-severity rules before moderate rules, and
  prevents duplicate pair output even if both orderings are supplied.
- Allergy alerts use normalized name equality plus substring matching for
  names of at least four characters; this is a heuristic and can produce false
  matches or miss non-obvious cross-reactivity.
- The checker does **not** model dose, duration, timing, renal or hepatic
  function, pregnancy, age, duplicated therapy, food interactions or
  contraindications beyond the listed pairs.
- `seed_drug_interactions()` skips an existing row by checking the ordered pair
  `(drug_a, drug_b)`. The current dataset contains no reversed duplicates, but
  future rules should preserve the unordered-pair uniqueness enforced by the
  `drug_interactions` table.
- The user interface must continue to present results as advisory warnings and
  require confirmation by a doctor or pharmacist. Overrides are recorded for
  audit but do not make the checker a clinical authority.

## Clinical Review and Provenance Items

1. **Add source metadata per rule.** Add authoritative references (for example,
   a formulary or drug-interaction database citation) and a reviewer/review
   date so the dataset can be audited without relying on repository history.
2. **Obtain pharmacist or clinician review.** Confirm severity labels and
   wording, especially `moderate` vs `high` triage, alcohol rules and the
   warfarin/paracetamol description, before using the checker outside the
   coursework demo.
3. **Expand medicine alias coverage carefully.** The alias map covers common
   brand names used in the demo; additions should be tested for collisions
   (for example, salts, combinations and look-alike names).
4. **Keep the dataset in sync with UI copy.** The checker page and help text
   must keep the advisory disclaimer and must not imply exhaustive interaction
   screening.

## Evidence in the Repository

- Rules and seeder: `seed.py` (`DRUG_INTERACTIONS`, `seed_drug_interactions()`).
- Matching and normalization: `app/models/drug_interaction_model.py`.
- Schema: `app/models/database.py` (`drug_interactions` and prescription tables).
- Tests: `tests/test_prescription_checker.py` (page/auth, advisory display,
  conflict matching, override flow, API and CSRF coverage).
- Related schema note: the normalized prescription tables and their
  rename-to-legacy migration are described in `docs/PROJECT_NOTES.md`.
