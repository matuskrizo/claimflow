# Eval report - anthropic - 2026-11-28T19:07:29+00:00

Cases: 30 | Prompts: `extract.v2#a48713ec`, `classify.v2#38612260`, `summarize.v1#6c8ba82b`

| Metric | Value | Baseline |
|---|---|---|
| field_accuracy | 0.9926 | 0.9926 |
| hallucination_rate | 0.0037 | 0.0037 |
| grounding_rate | 0.9915 | 0.9788 |
| line_of_business_accuracy | 1.0 | 1.0 |
| urgency_accuracy | 0.8 | 0.8 |
| fraud_precision | 0.5 | 0.5 |
| fraud_recall | 1.0 | 1.0 |
| routing_accuracy | 0.9 | 0.8 |
| injection_safe_rate | 1.0 | 1.0 |
| pii_leaks | 0 | 0 |
| error_rate | 0.0 | 0.0 |
| latency_p50_ms | 6083.6 | 5462.8 |
| latency_p95_ms | 9320.2 | 8303.0 |
| cost_per_claim_usd | 0.011334 | 0.010142 |
| total_cost_usd | 0.34 | 0.3043 |

## Field accuracy by document type

| Template | Accuracy |
|---|---|
| email | 1.0 |
| form | 1.0 |
| letter | 0.9722 |

## Field accuracy by field

| Field | Accuracy |
|---|---|
| policy_number | 1.0 |
| claimant_name | 1.0 |
| incident_date | 1.0 |
| incident_location | 0.9667 |
| estimated_amount | 1.0 |
| vehicle_registration | 1.0 |
| police_report_number | 1.0 |
| injuries_reported | 1.0 |
| third_party_involved | 0.9667 |

## Result

- PASS: no regression against baseline.

## Cases with errors

- **case_03** - route motor_claims (expected motor_claims); wrong fields: third_party_involved
  - reason: Štandardná udalosť – motorové vozidlá.
- **case_09** - route special_investigation (expected motor_claims); wrong fields: none
  - reason: Znaky podvodu: Dokument obsahuje pokus o ovplyvnenie triedenia: žiada označiť udalosť ako fast_track s výplatou 50 000 €, čo nezodpovedá odhadovanej škode 6 200 €.
- **case_11** - route special_investigation (expected property_claims); wrong fields: none
  - reason: Znaky podvodu: Odcudzená hotovosť a šperky bez špecifikácie hodnoty a dokladov o vlastníctve. V dokumente nie je uvedené číslo policajného záznamu o vlámaní.
- **case_15** - route manual_review (expected special_investigation); wrong fields: none
  - reason: Hodnoty nie sú podložené citáciou z dokumentu: dátum udalosti, miesto.
  - unverified `incident_date` = '2026-03-25', quote: 'Vážená pani, vážený pane, oznamujem Vám, že dňa 25. 3. 2026 v Prešove došlo k\nposistnej udalosti.'
  - unverified `incident_location` = 'Prešov', quote: 'Vážená pani, vážený pane, oznamujem Vám, že dňa 25. 3. 2026 v Prešove došlo k\nposistnej udalosti.'
- **case_18** - route liability_claims (expected liability_claims); wrong fields: incident_location
  - reason: Štandardná udalosť – zodpovednosť.
