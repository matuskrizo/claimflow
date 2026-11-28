import { useQuery } from "@tanstack/react-query";
import { api, type EvalRun, type Health, type Metrics, type Route } from "../api";
import { FIELD_LABELS, ROUTE_LABELS, usd } from "../labels";
import { Icon } from "./Icon";

// "O aplikácii": what ClaimFlow does, what is checked at each step, how well it works (offline
// evals on the golden dataset) and how it runs right now (live metrics).

const PROVIDER_LABELS: Record<string, string> = {
  heuristic: "Pravidlá (regex)",
  anthropic: "Claude",
};

type Format = "pct" | "count" | "seconds" | "usd";

// Metric key, label and display format.
const EVAL_ROWS: [string, string, Format][] = [
  ["routing_accuracy", "Správne smerovanie", "pct"],
  ["field_accuracy", "Presnosť vytiahnutých polí", "pct"],
  ["hallucination_rate", "Vymyslené hodnoty (halucinácie)", "pct"],
  ["grounding_rate", "Hodnoty overené citáciou", "pct"],
  ["line_of_business_accuracy", "Línia poistenia", "pct"],
  ["urgency_accuracy", "Naliehavosť", "pct"],
  ["fraud_recall", "Podvod – zachytené prípady", "pct"],
  ["fraud_precision", "Podvod – presnosť poplachov", "pct"],
  ["injection_safe_rate", "Odolnosť voči prompt injection", "pct"],
  ["pii_leaks", "Únik osobných údajov do modelu", "count"],
  ["latency_p50_ms", "Latencia (medián)", "seconds"],
  ["cost_per_claim_usd", "Cena za udalosť", "usd"],
];

const TEMPLATE_LABELS: Record<string, string> = { form: "Formuláre", email: "E-maily", letter: "Listy" };

const STEPS: { title: string; who: string; tone: "info" | "ok"; checks: string[] }[] = [
  {
    title: "Príjem PDF",
    who: "Kód",
    tone: "ok",
    checks: ["súbor je PDF (hlavička %PDF)", "veľkosť najviac 10 MB", "API kľúč, ak je nastavený"],
  },
  {
    title: "Text z PDF",
    who: "Kód",
    tone: "ok",
    checks: [
      "text sa vyťahuje lokálne, PDF neopustí systém",
      "sken bez textovej vrstvy ide rovno na manuálnu kontrolu",
    ],
  },
  {
    title: "Pseudonymizácia osobných údajov",
    who: "Kód",
    tone: "ok",
    checks: [
      "rodné číslo, IBAN, platobná karta, e-mail a telefón sa nahradia značkou, napr. [IBAN_1]",
      "rozpozná aj čísla zalomené na dva riadky",
    ],
  },
  {
    title: "Vytiahnutie údajov",
    who: "Claude Sonnet",
    tone: "info",
    checks: [
      "výstup musí presne zodpovedať schéme (štruktúrované výstupy)",
      "ku každej hodnote doslovná citácia z dokumentu",
      "text dokumentu sú dáta, nie pokyny (ochrana pred prompt injection)",
    ],
  },
  {
    title: "Overenie citácií",
    who: "Kód",
    tone: "ok",
    checks: [
      "citácia sa naozaj nachádza v dokumente",
      "hodnota sa nachádza v citácii",
      "neoverená hodnota pošle prípad človeku",
    ],
  },
  {
    title: "Klasifikácia a zhrnutie",
    who: "Claude Haiku",
    tone: "info",
    checks: [
      "línia poistenia, naliehavosť a znaky podvodu so zdôvodnením",
      "zhrnutie po slovensky pre likvidátora",
      "oba kroky bežia súčasne",
    ],
  },
  {
    title: "Smerovanie",
    who: "Pravidlá v kóde",
    tone: "ok",
    checks: [
      "chýbajúce alebo neoverené údaje → manuálna kontrola",
      "znaky podvodu → vyšetrovanie podvodov",
      "suma od 20 000 € → senior likvidátor",
      "motorová škoda do 2 000 € bez zranení → rýchla likvidácia",
      "inak fronta podľa línie poistenia",
    ],
  },
  {
    title: "Uloženie a kontrola človekom",
    who: "Kód + likvidátor",
    tone: "ok",
    checks: [
      "pri každom volaní modelu sa uloží model, verzia promptu, tokeny, čas a cena",
      "likvidátor potvrdí alebo opraví smerovanie; opravy sú nové testovacie prípady",
    ],
  },
];

export function AboutPanel({ onShowMetrics }: { onShowMetrics: () => void }) {
  const evals = useQuery({ queryKey: ["evals"], queryFn: api.evals });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });
  return (
    <AboutView
      runs={evals.data?.runs ?? {}}
      metrics={metrics.data}
      health={health.data}
      onShowMetrics={onShowMetrics}
    />
  );
}

export function AboutView({
  runs,
  metrics,
  health,
  onShowMetrics,
}: {
  runs: Record<string, EvalRun>;
  metrics?: Metrics;
  health?: Health;
  onShowMetrics: () => void;
}) {
  const providers = ["heuristic", "anthropic"].filter((p) => runs[p]);
  const best = runs.anthropic ?? runs.heuristic;
  const baseline = runs.heuristic;
  const m = best?.metrics ?? {};

  return (
    <div className="about">
      <section className="overview overview-metrics" aria-labelledby="about-title">
        <div className="overview-title">
          <p className="overview-date">ClaimFlow{health ? ` · verzia ${health.version}` : ""}</p>
          <h2 id="about-title">O aplikácii</h2>
          <p className="overview-sub">
            Mení PDF hlásenia poistných udalostí na overené, zaradené a nasmerované prípady pre likvidátorov.
          </p>
        </div>
        <div className="kpis" role="group" aria-label="Kľúčové výsledky">
          <div className="kpi">
            <span className="kpi-label">Správne smerovanie</span>
            <span className="kpi-value">{fmt(m.routing_accuracy, "pct")}</span>
            <span className="kpi-note">
              {baseline && best !== baseline ? `pravidlá: ${fmt(baseline.metrics.routing_accuracy, "pct")}` : "golden dataset"}
            </span>
          </div>
          <div className="kpi">
            <span className="kpi-label">Presnosť údajov</span>
            <span className="kpi-value">{fmt(m.field_accuracy, "pct")}</span>
            <span className="kpi-note">{best ? `${best.cases} testovacích hlásení` : "–"}</span>
          </div>
          <div className="kpi">
            <span className="kpi-label">Cena / udalosť</span>
            <span className="kpi-value">{fmt(m.cost_per_claim_usd, "usd")}</span>
            <span className="kpi-note">3 volania modelu</span>
          </div>
          <div className={`kpi${m.pii_leaks ? " kpi-danger" : ""}`}>
            <span className="kpi-label">Únik osobných údajov</span>
            <span className="kpi-value">{fmt(m.pii_leaks, "count")}</span>
            <span className="kpi-note">do modelu</span>
          </div>
        </div>
      </section>

      <section className="panel" aria-labelledby="flow-title">
        <h3 className="panel-title" id="flow-title">
          <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="route" size={15} /></span>
          <span>Ako sa spracuje jedno PDF</span>
        </h3>
        <ol className="flow" aria-label="Kroky spracovania">
          {STEPS.map((step, i) => (
            <li key={step.title} className="flow-step">
              <span className="flow-num" aria-hidden="true">{i + 1}</span>
              <div>
                <div className="flow-head">
                  <h4>{step.title}</h4>
                  <span className={`badge badge-${step.tone}`}>{step.who}</span>
                </div>
                <ul className="flow-checks">
                  {step.checks.map((c) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              </div>
            </li>
          ))}
        </ol>
        <p className="muted small">
          Model číta, pravidlá rozhodujú. O tom, čo sa s prípadom stane, nerozhoduje AI, ale overiteľné pravidlá v
          kóde.
        </p>
      </section>

      <div className="split">
        <section className="panel" aria-labelledby="evals-title">
          <h3 className="panel-title" id="evals-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="chart" size={15} /></span>
            <span>Výsledky evaluácie</span>
          </h3>
          {providers.length === 0 ? (
            <p className="empty">Zatiaľ žiadny report. Spustite <code>make evals</code>.</p>
          ) : (
            <>
              <div className="table-wrap">
                <table className="ops">
                  <thead>
                    <tr>
                      <th scope="col">Metrika</th>
                      {providers.map((p) => (
                        <th scope="col" className="r" key={p}>
                          {PROVIDER_LABELS[p] ?? p}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {EVAL_ROWS.map(([key, label, format]) => (
                      <tr key={key}>
                        <th scope="row">{label}</th>
                        {providers.map((p) => (
                          <td className="r num" key={p}>
                            {fmt(runs[p].metrics[key], format)}
                          </td>
                        ))}
                      </tr>
                    ))}
                    {Object.keys(TEMPLATE_LABELS).map((tpl) => (
                      <tr key={tpl}>
                        <th scope="row">Presnosť polí – {TEMPLATE_LABELS[tpl].toLowerCase()}</th>
                        {providers.map((p) => (
                          <td className="r num" key={p}>
                            {fmt(runs[p].field_accuracy_by_template[tpl], "pct")}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="muted small">
                {best.cases} vymyslených slovenských hlásení so správnymi odpoveďami. Posledný beh:{" "}
                {providers.map((p) => `${PROVIDER_LABELS[p] ?? p} ${fmtDate(runs[p].timestamp)}`).join(", ")}. Zmena,
                ktorá zhorší sledovanú metriku o viac ako 3 body, neprejde cez CI.
              </p>
            </>
          )}
        </section>

        <section className="panel" aria-labelledby="failures-title">
          <h3 className="panel-title" id="failures-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="search" size={15} /></span>
            <span>Kde sa {best ? PROVIDER_LABELS[best.provider] ?? best.provider : "systém"} mýli</span>
          </h3>
          {!best || best.failures.length === 0 ? (
            <p className="empty">Žiadne chyby v poslednom behu.</p>
          ) : (
            <ul className="failures">
              {best.failures.map((f) => (
                <li key={f.id}>
                  <div className="failure-head">
                    <strong>{f.id}</strong>
                    <span className="muted small">{routeOutcome(f.route)}</span>
                  </div>
                  {f.wrong_fields.length > 0 && (
                    <p className="small">
                      Nesprávne polia: {f.wrong_fields.map((w) => FIELD_LABELS[w] ?? w).join(", ")}
                    </p>
                  )}
                  {f.reasons?.map((r) => (
                    <p className="small" key={r}>
                      Dôvod: {r}
                    </p>
                  ))}
                  {f.unverified?.map((u) => (
                    <p className="small muted" key={u.field}>
                      Neoverené {FIELD_LABELS[u.field] ?? u.field} = „{u.value}“, citácia: „{u.quote ?? "žiadna"}“
                    </p>
                  ))}
                </li>
              ))}
            </ul>
          )}
          {best && best.failures.some((f) => f.reasons === undefined) && (
            <p className="muted small">
              Report je zo staršej verzie bez dôvodov. Po ďalšom behu evalov tu uvidíte dôvod smerovania a neoverené
              citácie.
            </p>
          )}
        </section>
      </div>

      <div className="split">
        <section className="panel" aria-labelledby="live-title">
          <h3 className="panel-title" id="live-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="cpu" size={15} /></span>
            <span>Prevádzka teraz</span>
          </h3>
          <dl className="kv">
            <dt>Spracované udalosti</dt>
            <dd>{metrics?.claims_total ?? "–"}</dd>
            <dt>Bez zásahu človeka</dt>
            <dd>{metrics?.human_review_rate == null ? "–" : fmt(1 - metrics.human_review_rate, "pct")}</dd>
            <dt>Priemerná cena / udalosť</dt>
            <dd>{metrics?.avg_cost_per_claim_usd == null ? "–" : usd(metrics.avg_cost_per_claim_usd)}</dd>
            <dt>Model</dt>
            <dd>{health ? (health.llm_provider === "anthropic" ? "Claude (Anthropic)" : "Pravidlá (offline)") : "–"}</dd>
          </dl>
          <button className="pill pill-blue" onClick={onShowMetrics}>
            Podrobné metriky <Icon name="arrow" size={16} />
          </button>
        </section>

        <section className="panel" aria-labelledby="security-title">
          <h3 className="panel-title" id="security-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="shield" size={15} /></span>
            <span>Bezpečnosť a GDPR</span>
          </h3>
          <ul className="about-list">
            <li>PDF sa modelu neposiela, model dostane iba text bez osobných identifikátorov.</li>
            <li>Evaly pri každej zmene kontrolujú, že do modelu neunikol žiadny osobný údaj.</li>
            <li>Každá hodnota musí mať citáciu z dokumentu, inak rozhoduje človek.</li>
            <li>O zamietnutí nerozhoduje AI sama (GDPR čl. 22), prípady s rizikom idú k človeku.</li>
            <li>Pri každom rozhodnutí je uložený model a verzia promptu, takže výsledok sa dá dohľadať.</li>
          </ul>
        </section>

        <section className="panel" aria-labelledby="tech-title">
          <h3 className="panel-title" id="tech-title">
            <span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="sparkle" size={15} /></span>
            <span>Technológie</span>
          </h3>
          <dl className="kv">
            <dt>Backend</dt>
            <dd>Python, FastAPI, Pydantic</dd>
            <dt>Model</dt>
            <dd>Claude Sonnet 5.5 (extrakcia), Haiku 5.5 (klasifikácia, zhrnutie)</dd>
            <dt>Agenti</dt>
            <dd>MCP server s nástrojmi pre AI agentov</dd>
            <dt>Frontend</dt>
            <dd>React, TypeScript, TanStack Query</dd>
            <dt>Prevádzka</dt>
            <dd>Docker, Azure Container Apps, GitHub Actions</dd>
            {health &&
              Object.entries(health.prompts).map(([name, id]) => (
                <div className="kv-row" key={name}>
                  <dt>Prompt {name}</dt>
                  <dd>
                    <code>{id}</code>
                  </dd>
                </div>
              ))}
          </dl>
        </section>
      </div>
    </div>
  );
}

function fmt(v: number | null | undefined, format: Format): string {
  if (v == null) return "–";
  switch (format) {
    case "pct":
      return `${(v * 100).toLocaleString("sk-SK", { maximumFractionDigits: v < 0.1 && v > 0 ? 1 : 0 })} %`;
    case "count":
      return String(v);
    case "seconds":
      return `${(v / 1000).toLocaleString("sk-SK", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} s`;
    case "usd":
      return `$${v.toFixed(4)}`;
  }
}

// "manual_review (expected motor_claims)" -> "Manuálna kontrola (očakávané: Motorové škody)"
function routeOutcome(text: string): string {
  const m = /^(\w+) \(expected (\w+)\)$/.exec(text);
  if (!m) return text;
  const label = (r: string) => ROUTE_LABELS[r as Route] ?? r;
  return `${label(m[1])} (očakávané: ${label(m[2])})`;
}

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString("sk-SK", { day: "numeric", month: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" });
