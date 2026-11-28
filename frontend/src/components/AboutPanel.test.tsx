import { render, screen, within } from "@testing-library/react";
import type { EvalRun } from "../api";
import { AboutView, describeCondition } from "./AboutPanel";

const run = (provider: string, routing: number, extra: Partial<EvalRun> = {}): EvalRun => ({
  provider,
  timestamp: "2026-11-27T21:45:00Z",
  cases: 30,
  prompts: {},
  metrics: { routing_accuracy: routing, field_accuracy: 0.99, pii_leaks: 0, cost_per_claim_usd: 0.0101 },
  field_accuracy_by_template: { form: 1, email: 1, letter: 0.97 },
  failures: [],
  ...extra,
});

const runs = {
  heuristic: run("heuristic", 0.4333),
  anthropic: run("anthropic", 0.8, {
    failures: [
      {
        id: "case_11",
        wrong_fields: [],
        route: "manual_review (expected property_claims)",
        errors: [],
        reasons: ["Hodnoty nie sú podložené citáciou z dokumentu: miesto."],
        unverified: [{ field: "incident_location", value: "Bratislava", quote: "v Bratislave" }],
      },
    ],
  }),
};

test("compares rules with Claude on the golden dataset", () => {
  render(<AboutView runs={runs} onShowMetrics={() => {}} />);

  const row = screen.getByRole("row", { name: /Správne smerovanie/ });
  expect(within(row).getByText("43 %")).toBeInTheDocument();
  expect(within(row).getByText("80 %")).toBeInTheDocument();
});

test("explains why a case failed, with the unverified quote", () => {
  render(<AboutView runs={runs} onShowMetrics={() => {}} />);

  expect(screen.getByText("Manuálna kontrola (očakávané: Majetkové škody)")).toBeInTheDocument();
  expect(screen.getByText(/Dôvod: Hodnoty nie sú podložené citáciou/)).toBeInTheDocument();
  expect(screen.getByText(/Neoverené Miesto = „Bratislava“, citácia: „v Bratislave“/)).toBeInTheDocument();
});

test("lists every pipeline step with what it checks", () => {
  render(<AboutView runs={{}} onShowMetrics={() => {}} />);

  const steps = within(screen.getByRole("list", { name: "Kroky spracovania" })).getAllByRole("heading", { level: 4 });
  expect(steps.map((s) => s.textContent)).toContain("Overenie citácií");
  expect(screen.getByText(/Zatiaľ žiadny report/)).toBeInTheDocument();
});

test("explains each routing rule in plain Slovak", () => {
  const rules = {
    required_fields: ["policy_number"],
    queues: { motor: "motor_claims" as const },
    rules: [
      {
        name: "Rýchla likvidácia",
        route: "fast_track" as const,
        human_review: false,
        when: [
          {
            reason: "r",
            missing_required: null,
            unverified: null,
            fraud_signals: null,
            amount_min: null,
            amount_max: 2000,
            line_of_business: ["motor"],
            injuries: false,
            policy_found: null,
            policy_covers_line: null,
            incident_before_policy_start: null,
            policy_age_days_max: null,
          },
        ],
      },
    ],
  };
  render(<AboutView runs={{}} rules={rules} onShowMetrics={() => {}} />);

  const rule = within(screen.getByRole("list", { name: "Pravidlá smerovania" })).getByRole("listitem");
  expect(rule).toHaveTextContent(
    "Ak ide o motorové vozidlá a odhad škody je najviac 2 000 € a dokument uvádza, že nikto nebol zranený",
  );
  expect(rule).toHaveTextContent("Rýchla likvidácia");
  expect(rule).toHaveTextContent("automaticky");
});

test("describes policy-register criteria in plain Slovak", () => {
  const base = {
    reason: "r", missing_required: null, unverified: null, fraud_signals: null, amount_min: null,
    amount_max: null, line_of_business: null, injuries: null, policy_found: null,
    policy_covers_line: null, incident_before_policy_start: null, policy_age_days_max: null,
  };
  expect(describeCondition({ ...base, policy_age_days_max: 14 })).toBe(
    "udalosť nastala najviac 14 dní po začiatku poistenia",
  );
  expect(describeCondition({ ...base, policy_found: false })).toBe("zmluva sa v registri nenašla");
});
