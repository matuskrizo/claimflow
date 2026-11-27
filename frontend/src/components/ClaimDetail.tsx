import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Claim, type Route } from "../api";
import {
  eur,
  FIELD_LABELS,
  LOB_LABELS,
  ROUTE_LABELS,
  STEP_LABELS,
  URGENCY_LABELS,
  usd,
} from "../labels";
import { RouteBadge } from "./RouteBadge";

export function ClaimDetail({ id }: { id: string }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["claim", id],
    queryFn: () => api.getClaim(id),
  });
  if (isLoading) return <p>Načítavam…</p>;
  if (isError || !data) return <p className="error">Udalosť sa nepodarilo načítať.</p>;
  return <ClaimView claim={data} />;
}

export function ClaimView({ claim }: { claim: Claim }) {
  const { routing, classification, summary } = claim;
  const unverified = claim.field_checks.filter((c) => !c.verified).length;

  return (
    <article className="detail">
      <header className="detail-header">
        <div>
          <h2>{(claim.extraction?.claimant_name as string) ?? claim.filename}</h2>
          <p className="muted">
            {claim.filename} · ID {claim.id}
          </p>
        </div>
        {routing && <RouteBadge route={routing.route} label={ROUTE_LABELS[routing.route]} />}
      </header>

      {routing && (
        <section className={`card decision${routing.needs_human_review ? " needs-review" : ""}`}>
          <h3>Rozhodnutie o smerovaní</h3>
          <p>
            <strong>{ROUTE_LABELS[routing.route]}</strong>
            {routing.needs_human_review ? " – vyžaduje kontrolu človekom" : " – automatické spracovanie"}
          </p>
          <ul>
            {routing.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </section>
      )}

      {summary && (
        <section className="card">
          <h3>Zhrnutie</h3>
          <p>{summary.summary_sk}</p>
          {summary.key_facts.length > 0 && (
            <ul>
              {summary.key_facts.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section className="card">
        <h3>
          Extrahované údaje{" "}
          <span className="muted small">
            ({claim.field_checks.length - unverified}/{claim.field_checks.length} overených citáciou)
          </span>
        </h3>
        <table>
          <caption className="visually-hidden">Extrahované polia s dôkazom z dokumentu</caption>
          <thead>
            <tr>
              <th scope="col">Pole</th>
              <th scope="col">Hodnota</th>
              <th scope="col">Citácia z dokumentu</th>
              <th scope="col">Overené</th>
            </tr>
          </thead>
          <tbody>
            {claim.field_checks.map((c) => (
              <tr key={c.field} className={c.verified ? undefined : "unverified"}>
                <th scope="row">{FIELD_LABELS[c.field] ?? c.field}</th>
                <td>{c.field === "estimated_amount" ? eur(Number(c.value)) : formatValue(c.value)}</td>
                <td className="quote">{c.evidence ? `„${c.evidence}“` : "–"}</td>
                <td>{c.verified ? "✓ áno" : "✗ nie"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {classification && (
        <section className="card">
          <h3>Klasifikácia</h3>
          <dl className="grid">
            <dt>Druh poistenia</dt>
            <dd>{LOB_LABELS[classification.line_of_business] ?? classification.line_of_business}</dd>
            <dt>Naliehavosť</dt>
            <dd>{URGENCY_LABELS[classification.urgency]}</dd>
            <dt>Istota modelu</dt>
            <dd>{Math.round(classification.confidence * 100)} %</dd>
            <dt>Signály podvodu</dt>
            <dd>{classification.fraud_signals.length ? classification.fraud_signals.join("; ") : "žiadne"}</dd>
          </dl>
          <p className="muted small">{classification.rationale}</p>
        </section>
      )}

      <section className="card">
        <h3>Ochrana údajov a prevádzka</h3>
        <p>
          Pred odoslaním do modelu anonymizované:{" "}
          {Object.keys(claim.pii_redactions).length
            ? Object.entries(claim.pii_redactions)
                .map(([k, v]) => `${k} (${v})`)
                .join(", ")
            : "nič"}
        </p>
        <table>
          <caption className="visually-hidden">Volania jazykového modelu</caption>
          <thead>
            <tr>
              <th scope="col">Krok</th>
              <th scope="col">Model</th>
              <th scope="col">Verzia promptu</th>
              <th scope="col">Tokeny (in/out)</th>
              <th scope="col">Latencia</th>
              <th scope="col">Cena</th>
            </tr>
          </thead>
          <tbody>
            {claim.llm_calls.map((c) => (
              <tr key={c.step} className={c.ok ? undefined : "unverified"}>
                <th scope="row">{STEP_LABELS[c.step] ?? c.step}</th>
                <td>{c.model}</td>
                <td>
                  <code>{c.prompt_version}</code>
                </td>
                <td>
                  {c.input_tokens}/{c.output_tokens}
                </td>
                <td>{c.ok ? `${Math.round(c.latency_ms)} ms` : `chyba: ${c.error}`}</td>
                <td>{usd(c.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">
          Spolu: {Math.round(claim.total_latency_ms)} ms, {usd(claim.total_cost_usd)}
        </p>
      </section>

      <ReviewForm claim={claim} />
    </article>
  );
}

function formatValue(v: string | null) {
  if (v === "True") return "áno";
  if (v === "False") return "nie";
  return v ?? "–";
}

function ReviewForm({ claim }: { claim: Claim }) {
  const queryClient = useQueryClient();
  const [route, setRoute] = useState<Route>(claim.routing?.route ?? "manual_review");
  const [comment, setComment] = useState("");
  const review = useMutation({
    mutationFn: () =>
      api.reviewClaim(claim.id, { reviewer: "likvidator", approved_route: route, comment: comment || undefined }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["claim", claim.id], updated);
      queryClient.invalidateQueries({ queryKey: ["claims"] });
    },
  });

  if (claim.review) {
    return (
      <section className="card">
        <h3>Kontrola likvidátorom</h3>
        <p>
          Schválené smerovanie: <strong>{ROUTE_LABELS[claim.review.approved_route]}</strong> ({claim.review.reviewer})
          {claim.review.comment && ` – ${claim.review.comment}`}
        </p>
      </section>
    );
  }

  return (
    <section className="card">
      <h3>Kontrola likvidátorom</h3>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          review.mutate();
        }}
      >
        <label htmlFor="route">Smerovanie</label>
        <select id="route" value={route} onChange={(e) => setRoute(e.target.value as Route)}>
          {Object.entries(ROUTE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <label htmlFor="comment">Poznámka</label>
        <textarea id="comment" value={comment} onChange={(e) => setComment(e.target.value)} rows={2} />
        <button type="submit" disabled={review.isPending}>
          Potvrdiť
        </button>
        {review.isError && <p className="error">Uloženie zlyhalo.</p>}
      </form>
    </section>
  );
}
