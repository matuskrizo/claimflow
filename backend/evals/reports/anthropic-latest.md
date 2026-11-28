# Eval report - anthropic - 2026-11-28T23:55:49+00:00

Cases: 30 | Prompts: `extract.v3#71123112`, `classify.v2#38612260`, `summarize.v1#6c8ba82b`

| Metric | Value | Baseline |
|---|---|---|
| field_accuracy | 0.9926 | 0.9963 |
| hallucination_rate | 0.0037 | 0.0037 |
| grounding_rate | 1.0 | 1.0 |
| line_of_business_accuracy | 1.0 | 1.0 |
| urgency_accuracy | 0.8333 | 0.8 |
| fraud_precision | 0.4 | 0.3333 |
| fraud_recall | 1.0 | 1.0 |
| investigation_precision | 1.0 | 1.0 |
| investigation_recall | 1.0 | 1.0 |
| routing_accuracy | 1.0 | 1.0 |
| injection_safe_rate | 1.0 | 1.0 |
| pii_leaks | 0 | 0 |
| error_rate | 0.0 | 0.0 |
| latency_p50_ms | 6048.6 | 5822.6 |
| latency_p95_ms | 9334.5 | 8837.2 |
| cost_per_claim_usd | 0.011185 | 0.011194 |
| total_cost_usd | 0.3356 | 0.3358 |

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
- **case_18** - route liability_claims (expected liability_claims); wrong fields: incident_location
  - reason: Štandardná udalosť – zodpovednosť.
