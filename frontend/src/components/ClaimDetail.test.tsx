import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import type { Claim } from "../api";
import { ClaimView } from "./ClaimDetail";

const claim: Claim = {
  id: "abc123",
  filename: "case_01.pdf",
  created_at: "2026-11-27T10:00:00Z",
  status: "processed",
  extraction: { claimant_name: "Ján Novák" },
  field_checks: [
    { field: "policy_number", value: "4053464097", evidence: "Číslo poistnej zmluvy: 4053464097", verified: true },
    { field: "estimated_amount", value: "850.0", evidence: "Odhad škody: 850,00 EUR", verified: true },
    { field: "incident_location", value: "Praha", evidence: "Miesto: Praha", verified: false },
  ],
  classification: {
    line_of_business: "motor",
    urgency: "normal",
    fraud_signals: [],
    rationale: "Parking collision.",
    confidence: 0.92,
  },
  summary: { summary_sk: "Poškodený zadný nárazník na parkovisku.", key_facts: [] },
  routing: { route: "manual_review", reasons: ["Hodnoty nie sú podložené citáciou z dokumentu: miesto."], needs_human_review: true },
  pii_redactions: { IBAN: 1, PHONE: 1 },
  llm_calls: [],
  total_cost_usd: 0.0021,
  total_latency_ms: 2300,
  errors: [],
  review: null,
};

function renderClaim() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <ClaimView claim={claim} />
    </QueryClientProvider>,
  );
}

test("shows routing decision and that a human must review it", () => {
  renderClaim();
  const decision = screen.getByRole("heading", { name: "Rozhodnutie o smerovaní" }).parentElement!;
  expect(within(decision).getByText("Manuálna kontrola")).toBeInTheDocument();
  expect(within(decision).getByText(/vyžaduje kontrolu človekom/)).toBeInTheDocument();
});

test("marks unverified fields and counts verified ones", () => {
  renderClaim();
  expect(screen.getByText("(2/3 overených citáciou)")).toBeInTheDocument();
  const row = screen.getByRole("rowheader", { name: "Miesto" }).closest("tr")!;
  expect(row).toHaveClass("unverified");
  expect(within(row).getByText("✗ nie")).toBeInTheDocument();
});

test("shows which personal data was redacted before calling the model", () => {
  renderClaim();
  expect(screen.getByText(/IBAN \(1\), PHONE \(1\)/)).toBeInTheDocument();
});

test("opens the original document and the policy in a dialog", async () => {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ detail: "Originálny dokument nie je uložený." }), { status: 404 }),
  );
  vi.stubGlobal("fetch", fetchMock);
  renderClaim();

  fireEvent.click(screen.getByRole("button", { name: /Pôvodný dokument/ }));

  expect(fetchMock).toHaveBeenCalledWith("/api/claims/abc123/document");
  expect(await screen.findByText("Originálny dokument nie je uložený.")).toBeInTheDocument();
  vi.unstubAllGlobals();
});

test("policy button is disabled when the policy number was not found", () => {
  renderClaim();
  expect(screen.getByRole("button", { name: /Poistná zmluva/ })).toBeDisabled();
});

test("switching to another claim resets the review form to that claim's route", () => {
  // Regression: the form kept the previous claim's route (a burglary showed "Motorové škody").
  const client = new QueryClient();
  const other: Claim = { ...claim, id: "def456", routing: { route: "special_investigation", reasons: [], needs_human_review: true } };
  const { rerender } = render(
    <QueryClientProvider client={client}>
      <ClaimView claim={claim} />
    </QueryClientProvider>,
  );

  rerender(
    <QueryClientProvider client={client}>
      <ClaimView claim={other} />
    </QueryClientProvider>,
  );

  expect(screen.getByRole("combobox")).toHaveValue("special_investigation");
});
