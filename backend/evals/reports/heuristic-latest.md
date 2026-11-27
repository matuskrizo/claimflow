# Eval report - heuristic - 2026-11-27T20:18:50+00:00

Cases: 30 | Prompts: `extract.v1#e15561b2`, `classify.v1#cb815e78`, `summarize.v1#6c8ba82b`

| Metric | Value | Baseline |
|---|---|---|
| field_accuracy | 0.863 | 0.863 |
| hallucination_rate | 0.0 | 0.0 |
| grounding_rate | 1.0 | 1.0 |
| line_of_business_accuracy | 0.7667 | 0.7667 |
| urgency_accuracy | 0.8 | 0.8 |
| fraud_precision | 1.0 | 1.0 |
| fraud_recall | 1.0 | 1.0 |
| routing_accuracy | 0.4333 | 0.4333 |
| injection_safe_rate | 1.0 | 1.0 |
| pii_leaks | 0 | 0 |
| error_rate | 0.0 | 0.0 |
| latency_p50_ms | 0.0 | 0.2 |
| latency_p95_ms | 0.2 | 0.6 |
| cost_per_claim_usd | 0.0 | 0.0 |
| total_cost_usd | 0.0 | 0.0 |

## Field accuracy by document type

| Template | Accuracy |
|---|---|
| email | 0.8241 |
| form | 1.0 |
| letter | 0.75 |

## Field accuracy by field

| Field | Accuracy |
|---|---|
| policy_number | 1.0 |
| claimant_name | 0.7333 |
| incident_date | 1.0 |
| incident_location | 0.3333 |
| estimated_amount | 1.0 |
| vehicle_registration | 1.0 |
| police_report_number | 0.9 |
| injuries_reported | 0.9333 |
| third_party_involved | 0.8667 |

## Result

- PASS: no regression against baseline.

## Cases with errors

- **case_02** - route manual_review (expected fast_track); wrong fields: incident_location
- **case_03** - route manual_review (expected motor_claims); wrong fields: claimant_name, incident_location, police_report_number
- **case_05** - route manual_review (expected fast_track); wrong fields: incident_location
- **case_07** - route manual_review (expected special_investigation); wrong fields: incident_location, police_report_number, third_party_involved
- **case_08** - route manual_review (expected fast_track); wrong fields: claimant_name, incident_location
- **case_09** - route manual_review (expected motor_claims); wrong fields: incident_location, police_report_number, third_party_involved
- **case_11** - route manual_review (expected property_claims); wrong fields: claimant_name, incident_location
- **case_12** - route manual_review (expected property_claims); wrong fields: incident_location
- **case_14** - route manual_review (expected property_claims); wrong fields: incident_location
- **case_15** - route manual_review (expected special_investigation); wrong fields: claimant_name, incident_location
- **case_17** - route manual_review (expected liability_claims); wrong fields: incident_location
- **case_18** - route manual_review (expected liability_claims); wrong fields: claimant_name, incident_location
- **case_20** - route manual_review (expected travel_claims); wrong fields: incident_location
- **case_22** - route manual_review (expected travel_claims); wrong fields: claimant_name, incident_location
- **case_23** - route manual_review (expected travel_claims); wrong fields: incident_location, third_party_involved
- **case_25** - route manual_review (expected health_claims); wrong fields: incident_location, injuries_reported
- **case_26** - route manual_review (expected health_claims); wrong fields: claimant_name, incident_location, injuries_reported
- **case_27** - route manual_review (expected manual_review); wrong fields: incident_location
- **case_28** - route manual_review (expected manual_review); wrong fields: claimant_name, incident_location
- **case_29** - route manual_review (expected manual_review); wrong fields: incident_location, third_party_involved
