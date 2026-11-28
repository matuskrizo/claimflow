import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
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
import { DocumentDialog } from "./DocumentDialog";
import { Icon, type IconName } from "./Icon";
import { RouteBadge, routeTone } from "./RouteBadge";

function PanelTitle({ icon, children }: { icon: IconName; children: ReactNode }) {
  return (
    <h3 className="panel-title">
      <span className="icon-tile icon-tile-sm" aria-hidden="true">
        <Icon name={icon} size={15} />
      </span>
      <span>{children}</span>
    </h3>
  );
}

export function ClaimDetail({ id }: { id: string }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["claim", id],
    queryFn: () => api.getClaim(id),
  });
  if (isLoading) return <DetailSkeleton />;
  if (isError || !data) return <p className="error panel">Udalosť sa nepodarilo načítať. Skúste ju vybrať znova.</p>;
  return <ClaimView claim={data} />;
}

function DetailSkeleton() {
  return (
    <div className="skeleton" aria-busy="true" aria-label="Načítavam udalosť">
      <span style={{ width: "40%", height: "2rem" }} />
      <span style={{ width: "25%" }} />
      <span style={{ height: "8rem" }} />
      <span style={{ height: "14rem" }} />
    </div>
  );
}

// Keyed by claim id: local state (review form, open dialog) must never leak from one claim to the
// next when the handler switches cases.
export function ClaimView({ claim }: { claim: Claim }) {
  return <ClaimViewBody key={claim.id} claim={claim} />;
}

function ClaimViewBody({ claim }: { claim: Claim }) {
  const { routing, classification, summary } = claim;
  const verified = claim.field_checks.filter((c) => c.verified).length;
  const total = claim.field_checks.length;
  const amount = claim.extraction?.estimated_amount as number | undefined;
  const lob = classification ? LOB_LABELS[classification.line_of_business] ?? classification.line_of_business : null;
  const policyNumber = (claim.extraction?.policy_number as string | null | undefined) ?? null;
  const [openDoc, setOpenDoc] = useState<"document" | "policy" | null>(null);
  const [copied, setCopied] = useState(false);
  const copyLink = async () => {
    await navigator.clipboard?.writeText(`${window.location.origin}/?udalost=${claim.id}`);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <article className="detail">
      <header className="detail-header">
        <div className="detail-title">
          <h2>
            {(claim.extraction?.claimant_name as string) ?? claim.filename}
            {amount != null && <span className="detail-amount">{eur(amount)}</span>}
          </h2>
          <dl className="detail-facts">
            {lob && (
              <div>
                <dt>Druh poistenia</dt>
                <dd>{lob}</dd>
              </div>
            )}
            <div>
              <dt>Dokument</dt>
              <dd>{claim.filename}</dd>
            </div>
            <div>
              <dt>ID</dt>
              <dd className="mono">{claim.id}</dd>
            </div>
          </dl>
          <div className="doc-actions">
            <button className="pill pill-outline" onClick={() => setOpenDoc("document")}>
              <Icon name="file" size={16} /> Pôvodný dokument
            </button>
            <button
              className="pill pill-outline"
              onClick={() => setOpenDoc("policy")}
              disabled={!policyNumber}
              title={policyNumber ? undefined : "Číslo zmluvy sa v dokumente nenašlo"}
            >
              <Icon name="shield" size={16} /> {policyNumber ? `Poistná zmluva č. ${policyNumber}` : "Poistná zmluva"}
            </button>
            <button className="pill pill-outline" onClick={copyLink} aria-live="polite">
              <Icon name="arrow" size={16} /> {copied ? "Odkaz skopírovaný" : "Kopírovať odkaz"}
            </button>
          </div>
        </div>
        {routing && <RouteBadge route={routing.route} label={ROUTE_LABELS[routing.route]} size="lg" />}
      </header>

      {openDoc === "document" && (
        <DocumentDialog
          title={`Pôvodný dokument – ${claim.filename}`}
          path={api.documentUrl(claim.id)}
          onClose={() => setOpenDoc(null)}
        />
      )}
      {openDoc === "policy" && policyNumber && (
        <DocumentDialog
          title={`Poistná zmluva č. ${policyNumber}`}
          path={api.policyUrl(policyNumber)}
          onClose={() => setOpenDoc(null)}
        />
      )}

      {routing ? (
        <section
          className={`decision tone-${routeTone(routing.route)}${routing.needs_human_review ? " needs-review" : ""}`}
        >
          <div className="decision-main">
            <h3>Rozhodnutie o smerovaní</h3>
            <p className="decision-route">
              <strong>{ROUTE_LABELS[routing.route]}</strong>
              <span className={`decision-mode${routing.needs_human_review ? " human" : ""}`}>
                {routing.needs_human_review ? "vyžaduje kontrolu človekom" : "automatické spracovanie"}
              </span>
            </p>
            <ul className="reasons">
              {routing.reasons.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
            {routing.rule && <p className="decision-rule">Rozhodlo pravidlo: {routing.rule}</p>}
          </div>
          <ReviewForm claim={claim} />
        </section>
      ) : (
        <section className="panel">
          <ReviewForm claim={claim} />
        </section>
      )}

      {claim.errors.length > 0 && (
        <section className="panel panel-error">
          <h3>Chyby pri spracovaní</h3>
          <ul>
            {claim.errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </section>
      )}

      <div className="split">
        {summary && (
          <section className="panel">
            <PanelTitle icon="file">Zhrnutie</PanelTitle>
            <p className="summary-text">{summary.summary_sk}</p>
            {summary.key_facts.length > 0 && (
              <ul className="facts">
                {summary.key_facts.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            )}
          </section>
        )}

        {classification && (
          <section className="panel">
            <PanelTitle icon="cpu">Klasifikácia</PanelTitle>
            <dl className="kv">
              <dt>Druh poistenia</dt>
              <dd>{lob}</dd>
              <dt>Naliehavosť</dt>
              <dd>
                <span className={`urgency urgency-${classification.urgency}`}>
                  {URGENCY_LABELS[classification.urgency]}
                </span>
              </dd>
              <dt>Istota modelu</dt>
              <dd>
                <span className="meter" aria-hidden="true">
                  <span style={{ width: `${Math.round(classification.confidence * 100)}%` }} />
                </span>
                <span className="num">{Math.round(classification.confidence * 100)} %</span>
              </dd>
              <dt>Signály podvodu</dt>
              <dd>
                {classification.fraud_signals.length ? (
                  <ul className="signals">
                    {classification.fraud_signals.map((s) => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                ) : (
                  "žiadne"
                )}
              </dd>
            </dl>
            <p className="muted small rationale">{classification.rationale}</p>
          </section>
        )}
      </div>

      <section className="panel">
        <div className="panel-head">
          <h3 className="panel-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true">
              <Icon name="quote" size={15} />
            </span>
            <span>Extrahované údaje</span>{" "}
            <span className="muted small">
              ({verified}/{total} overených citáciou)
            </span>
          </h3>
          <span className="legend">
            <mark>zvýraznené</mark> = citácia nájdená v dokumente
          </span>
        </div>
        <div className="table-wrap">
          <table className="evidence">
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
                  <td className="value">
                    {c.field === "estimated_amount" ? eur(Number(c.value)) : formatValue(c.value)}
                  </td>
                  <td className="quote">{c.evidence ? <q>{c.evidence}</q> : "–"}</td>
                  <td>
                    <span className={`check ${c.verified ? "check-ok" : "check-no"}`}>
                      {c.verified ? "✓ áno" : "✗ nie"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <PanelTitle icon="shield">Ochrana údajov a prevádzka</PanelTitle>
        <p className="pii">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path
              d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinejoin="round"
            />
          </svg>
          <span>
            Pred odoslaním do modelu anonymizované:{" "}
            {Object.keys(claim.pii_redactions).length
              ? Object.entries(claim.pii_redactions)
                  .map(([k, v]) => `${k} (${v})`)
                  .join(", ")
              : "nič"}
          </span>
        </p>
        <div className="table-wrap">
          <table className="ops">
            <caption className="visually-hidden">Volania jazykového modelu</caption>
            <thead>
              <tr>
                <th scope="col">Krok</th>
                <th scope="col">Model</th>
                <th scope="col">Verzia promptu</th>
                <th scope="col" className="r">
                  Tokeny (in/out)
                </th>
                <th scope="col" className="r">
                  Latencia
                </th>
                <th scope="col" className="r">
                  Cena
                </th>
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
                  <td className="r num">
                    {c.input_tokens}/{c.output_tokens}
                  </td>
                  <td className="r num">{c.ok ? `${Math.round(c.latency_ms)} ms` : `chyba: ${c.error}`}</td>
                  <td className="r num">{usd(c.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row" colSpan={4}>
                  Spolu
                </th>
                <td className="r num">{Math.round(claim.total_latency_ms)} ms</td>
                <td className="r num">{usd(claim.total_cost_usd)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </section>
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
      <div className="review review-done">
        <h3>Kontrola likvidátorom</h3>
        <p>
          <span className="check check-ok">✓ Potvrdené</span>
        </p>
        <p>
          Smerovanie: <strong>{ROUTE_LABELS[claim.review.approved_route]}</strong>
          <br />
          <span className="muted small">Kontroloval: {claim.review.reviewer}</span>
        </p>
        {claim.review.comment && <p className="review-comment">{claim.review.comment}</p>}
      </div>
    );
  }

  return (
    <div className="review">
      <div className="review-head">
        <span className="icon-tile" aria-hidden="true">
          <Icon name="check" size={18} />
        </span>
        <div>
          <span className="review-kicker">Kontrola likvidátorom</span>
          <h3>Potvrďte smerovanie</h3>
        </div>
      </div>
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
        <textarea
          id="comment"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          rows={2}
          placeholder="Voliteľné"
        />
        <button type="submit" className="pill pill-blue pill-block" disabled={review.isPending}>
          {review.isPending ? "Ukladám…" : "Potvrdiť smerovanie"} <Icon name="arrow" size={16} />
        </button>
        {review.isError && <p className="error">Uloženie zlyhalo. Skúste to znova.</p>}
      </form>
    </div>
  );
}
