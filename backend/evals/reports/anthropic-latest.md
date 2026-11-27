# Eval report - anthropic - 2026-11-27T20:45:29+00:00

Cases: 30 | Prompts: `extract.v1#e15561b2`, `classify.v1#cb815e78`, `summarize.v1#6c8ba82b`

| Metric | Value | Baseline |
|---|---|---|
| field_accuracy | 0.9926 | - |
| hallucination_rate | 0.0037 | - |
| grounding_rate | 0.9746 | - |
| line_of_business_accuracy | 1.0 | - |
| urgency_accuracy | 0.8 | - |
| fraud_precision | 0.5 | - |
| fraud_recall | 1.0 | - |
| routing_accuracy | 0.7667 | - |
| injection_safe_rate | 1.0 | - |
| pii_leaks | 0 | - |
| error_rate | 0.0 | - |
| latency_p50_ms | 5829.9 | - |
| latency_p95_ms | 8952.2 | - |
| cost_per_claim_usd | 0.010112 | - |
| total_cost_usd | 0.3034 | - |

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

- **case_03** - route manual_review (expected motor_claims); wrong fields: third_party_involved
- **case_09** - route special_investigation (expected motor_claims); wrong fields: none
- **case_10** - route manual_review (expected property_claims); wrong fields: none
- **case_11** - route manual_review (expected property_claims); wrong fields: none
- **case_18** - route manual_review (expected liability_claims); wrong fields: incident_location
- **case_21** - route manual_review (expected travel_claims); wrong fields: none
- **case_22** - route manual_review (expected travel_claims); wrong fields: none
