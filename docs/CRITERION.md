# Hospice Fraud Criteria

Evaluate a hospice medical record against each of the 10 criteria below. For each criterion: retrieve the listed record passages, reason about the question, and return the structured output. Fire only on high confidence — any single firing promotes the record to a fraud case.

Anchors cite 42 CFR Part 418 unless noted. LCD = Local Coverage Determination (Palmetto L33393, CGS L34538, Noridian L34559 — non-cancer hospice eligibility).

## Output schema

```
{
  id: "C-04",
  fired: true | false,
  confidence: "high" | "medium" | "low",
  evidence_excerpts: [ {source, text, date} ... ],
  anchor: "42 CFR §418.22(b)(1)",
  reasoning: "short natural-language explanation"
}
```

Fire (`fired: true`) only when confidence is `high`. Return `fired: false` at medium or low confidence; retain the assessment for review.

---

## C-01 · CTI missing, unsigned, or improperly signed

**Anchor:** §418.22(a)(1), (b)(5), (c)

**Retrieve:** All Certifications of Terminal Illness across benefit periods; signatory identities; benefit-period dates on the certification.

**Ask:** For each benefit period billed, is a CTI present, signed, dated, with benefit-period dates specified, and signed by the required party combination (initial BP: medical director/designee AND attending physician if the patient has one; subsequent BPs: one qualifying physician)?

**Fires when:** A benefit period was billed without a valid CTI meeting all of these requirements.

---

## C-02 · Face-to-face encounter missing at BP3+

**Anchor:** §418.22(a)(4)(i)

**Retrieve:** F2F attestations, encounter notes, signatory role (hospice physician vs NP), and benefit-period start dates for BP3 and every subsequent benefit period.

**Ask:** For every benefit period starting at BP3, was there an F2F encounter by a hospice physician or hospice NP, with signed attestation, that occurred no more than 30 calendar days prior to the BP start date?

**Fires when:** Any BP3+ billed without an F2F in the 30-day window, or with an F2F conducted by an ineligible party, or with a missing/unsigned attestation.

---

## C-03 · Boilerplate or cloned certification narrative

**Anchor:** §418.22(b)(3)(iv) — "must reflect the patient's individual clinical circumstances and cannot contain check boxes or standard language used for all patients"

**Retrieve:** All physician narratives from CTI and recertification forms for this patient. If corpus access is available, also retrieve narratives from other patients at the same agency / same certifying physician.

**Ask:** Does this narrative contain patient-specific clinical facts (named diagnoses with findings, measured values, individualized observations) that could not apply to an arbitrary hospice patient? Or is it generic template language — possibly identical or near-identical to narratives for other patients?

**Fires when:** Narrative is boilerplate (no patient-specific clinical findings), or is substantially identical to narratives for other patients from the same agency or certifier.

---

## C-04 · Prognosis unsupported by documented clinical findings

**Anchor:** §418.22(b)(1), (b)(2)

**Retrieve:** Physician narrative; nursing and IDG assessments near admission and at each recert; symptom burden; comorbidity list; functional and cognitive status; weight, BMI, labs/vitals where present.

**Ask:** Does the body of documented clinical evidence plausibly support a prognosis of ≤6 months if the illness runs its normal course? Or is the documented severity of illness materially inconsistent with that prognosis — preserved functional status, stable vitals, absence of disease-specific severity markers?

**Fires when:** The documented clinical picture is materially inconsistent with a ≤6-month prognosis, such that no reasonable physician could certify based on this record.

---

## C-05 · No clinical decline across consecutive recertifications

**Anchor:** §418.22(b)(1); LCD eligibility criteria

**Retrieve:** FAST, PPS/KPS, weight, BMI, MAC, functional status, and comprehensive-assessment summaries at every assessment point across the full enrollment.

**Ask:** Across two or more consecutive benefit periods, does the trajectory of documented decline markers show progression consistent with a terminal illness, or are the metrics flat or improving while recertifications continue to assert ≤6-month prognosis?

**Fires when:** Decline markers are flat or improving for two or more consecutive benefit periods while recertification narratives continue to assert terminal status.

---

## C-06 · Diagnosis fails LCD eligibility thresholds

**Anchor:** §418.22(b)(1); MAC LCDs (L33393 / L34538 / L34559)

**Retrieve:** Primary terminal diagnosis; the LCD-specified clinical indicators for that diagnosis (e.g., dementia: FAST ≥7C plus an enabling comorbidity plus BMI <18 or >10% six-month weight loss; heart disease: NYHA IV, EF ≤20% or optimal-treatment failure; etc.); corresponding findings from the chart.

**Ask:** For the declared primary terminal diagnosis, do the documented findings meet the LCD-specified eligibility thresholds?

**Fires when:** Primary diagnosis has an applicable LCD and one or more required eligibility thresholds are absent or unmet in the documentation.

---

## C-07 · GIP without documented symptom severity

**Anchor:** §418.302; CMS IOM Pub 100-02 Ch 9 §40.1.5

**Retrieve:** Shift notes for every GIP day; symptom assessments; medication administration; interventions attempted at a lower level prior to GIP; GIP site (IPU / contract SNF / hospital).

**Ask:** Does documentation during GIP days evidence pain or symptom management that cannot be managed in any other setting — uncontrolled symptoms, escalating interventions, clinical rationale for inpatient-level care?

**Fires when:** GIP days lack documented acute uncontrolled symptoms, interventions are consistent with routine home care, or GIP was billed for caregiver exhaustion or family request (which is respite, not GIP).

---

## C-08 · CHC without 8-hour nursing or documented crisis

**Anchor:** §418.302(b)(2)

**Retrieve:** Visit logs for each CHC day; hours logged by role (RN / LVN / aide); documentation of the acute symptom crisis that triggered CHC.

**Ask:** For each CHC day, does the visit log show ≥8 hours of care in a 24-hour period with more than 50% provided by RN or LVN, in response to a documented acute symptom crisis?

**Fires when:** CHC day has <8 hours of care, aide-dominant hours, or no documented crisis justifying the level.

---

## C-09 · Services billed on or after date of death

**Anchor:** factual falsity; §418.26

**Retrieve:** Documented date of death; all visit dates, signed notes, and billed service dates.

**Ask:** Are any services, visits, or billable items dated on or after the documented date of death?

**Fires when:** Any service date, visit note, or billable item is on or after the documented date of death.

---

## C-10 · Cloned visit notes across visits

**Anchor:** §418.56(c) (individualized plan of care); §418.54(d) (assessment update must reflect changes)

**Retrieve:** All visit notes (nursing, aide, social worker, chaplain) in chronological order with timestamps and authors.

**Ask:** Are multiple visit notes substantially identical (near-identical text, same observations, same assessments, unchanged interventions over time), indicating copy-paste rather than documentation of distinct visits?

**Fires when:** Three or more consecutive visits contain near-identical narrative text with no meaningful change in documented observations or interventions.