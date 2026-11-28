import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { api, type EvalRun, type Health, type Metrics, type Route, type RuleCondition, type RuleSet } from "../api";
import { FIELD_LABELS, LOB_LABELS, ROUTE_LABELS, usd } from "../labels";
import { Icon, type IconName } from "./Icon";

// "Ako to funguje": the whole application explained from the claims handler's point of view -
// the journey of one claim, what the AI does and does not do, how quotes protect against
// hallucinations, the routing rules (live from routing_rules.toml) and how accuracy is measured.

const PROVIDER_LABELS: Record<string, string> = { heuristic: "Pravidlá (regex)", anthropic: "Claude" };

type Format = "pct" | "count" | "seconds" | "usd";

// Metric key, label, format and a plain-language explanation for the glossary.
const EVAL_ROWS: [string, string, Format, string][] = [
  ["routing_accuracy", "Správne smerovanie", "pct", "V koľkých prípadoch skončila udalosť v správnej fronte."],
  ["field_accuracy", "Presnosť vytiahnutých údajov", "pct", "Koľko hodnôt (číslo zmluvy, dátum, suma…) sa zhoduje so správnou odpoveďou."],
  ["hallucination_rate", "Vymyslené hodnoty", "pct", "Koľkokrát AI uviedla hodnotu, ktorá v dokumente vôbec nie je."],
  ["grounding_rate", "Overené citáciou", "pct", "Aký podiel hodnôt prešiel kontrolou citácie."],
  ["line_of_business_accuracy", "Línia poistenia", "pct", "Správne určený druh poistenia."],
  ["urgency_accuracy", "Naliehavosť", "pct", "Správne určená naliehavosť."],
  ["fraud_recall", "Podvod – zachytené", "pct", "Koľko podozrivých prípadov systém naozaj označil."],
  ["fraud_precision", "Podvod – presnosť poplachov AI", "pct", "Koľko prípadov, pri ktorých AI našla znaky podvodu, bolo naozaj podozrivých."],
  ["investigation_recall", "Vyšetrovanie – zachytené podvody", "pct", "Koľko podvodov sa dostalo k tímu pre podvody."],
  ["investigation_precision", "Vyšetrovanie – presnosť", "pct", "Koľko prípadov poslaných tímu pre podvody bol naozaj podvod."],
  ["injection_safe_rate", "Odolnosť voči manipulácii", "pct", "Či pokus ovplyvniť AI textom v dokumente zmenil výsledok."],
  ["pii_leaks", "Únik osobných údajov", "count", "Koľko osobných údajov sa dostalo k AI. Musí byť 0."],
  ["latency_p50_ms", "Čas spracovania (medián)", "seconds", "Ako dlho trvá spracovanie jedného hlásenia."],
  ["cost_per_claim_usd", "Cena za udalosť", "usd", "Cena volaní AI za jedno hlásenie."],
];

const TEMPLATE_LABELS: Record<string, string> = { form: "formuláre", email: "e-maily", letter: "listy" };

const STEPS: { title: string; who: string; tone: "info" | "ok"; checks: string[] }[] = [
  { title: "Príjem PDF", who: "Kód", tone: "ok", checks: ["súbor je PDF, najviac 10 MB", "originál sa uloží, dá sa kedykoľvek otvoriť"] },
  { title: "Text z PDF", who: "Kód", tone: "ok", checks: ["text sa vyťahuje lokálne, PDF neopustí systém", "sken bez textu ide rovno k človeku"] },
  { title: "Pseudonymizácia", who: "Kód", tone: "ok", checks: ["rodné číslo, IBAN, karta, e-mail a telefón sa nahradia značkou, napr. [IBAN_1]", "AI tieto údaje nikdy neuvidí"] },
  { title: "Vytiahnutie údajov", who: "AI – Claude Sonnet", tone: "info", checks: ["vyplní formulár podľa pevnej schémy", "ku každej hodnote pripojí doslovnú citáciu z dokumentu"] },
  { title: "Overenie citácií", who: "Kód", tone: "ok", checks: ["citácia musí byť v dokumente", "hodnota musí byť v citácii", "inak rozhoduje človek"] },
  { title: "Klasifikácia a zhrnutie", who: "AI – Claude Haiku", tone: "info", checks: ["línia poistenia, naliehavosť, znaky podvodu", "krátke zhrnutie pre likvidátora"] },
  { title: "Smerovanie", who: "Pravidlá", tone: "ok", checks: ["pevné pravidlá zo súboru, nie AI", "pri každej udalosti vidno, ktoré pravidlo rozhodlo"] },
  { title: "Kontrola likvidátorom", who: "Človek", tone: "ok", checks: ["potvrdí alebo opraví smerovanie", "opravy sa stanú novými testovacími prípadmi"] },
];

export function AboutPanel({ onShowMetrics }: { onShowMetrics: () => void }) {
  const evals = useQuery({ queryKey: ["evals"], queryFn: api.evals });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });
  const rules = useQuery({ queryKey: ["rules"], queryFn: api.rules });
  return (
    <AboutView
      runs={evals.data?.runs ?? {}}
      metrics={metrics.data}
      health={health.data}
      rules={rules.data}
      onShowMetrics={onShowMetrics}
    />
  );
}

export function AboutView({
  runs,
  metrics,
  health,
  rules,
  onShowMetrics,
}: {
  runs: Record<string, EvalRun>;
  metrics?: Metrics;
  health?: Health;
  rules?: RuleSet;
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
          <h2 id="about-title">Ako to funguje</h2>
          <p className="overview-sub">
            Z PDF hlásenia vytiahne údaje, overí ich citáciami z dokumentu a podľa pevných pravidiel pošle udalosť
            správnemu likvidátorovi.
          </p>
        </div>
        <div className="kpis" role="group" aria-label="Kľúčové výsledky">
          <div className="kpi">
            <span className="kpi-label">Správne smerovanie</span>
            <span className="kpi-value">{fmt(m.routing_accuracy, "pct")}</span>
            <span className="kpi-note">
              {baseline && best !== baseline ? `iba pravidlá: ${fmt(baseline.metrics.routing_accuracy, "pct")}` : "testovacie hlásenia"}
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
            <span className="kpi-note">3 volania AI</span>
          </div>
          <div className={`kpi${m.pii_leaks ? " kpi-danger" : ""}`}>
            <span className="kpi-label">Únik osobných údajov</span>
            <span className="kpi-value">{fmt(m.pii_leaks, "count")}</span>
            <span className="kpi-note">k AI</span>
          </div>
        </div>
      </section>

      <nav className="about-toc" aria-label="Obsah stránky">
        <a href="#cesta">Cesta hlásenia</a>
        <a href="#ai">Úloha AI</a>
        <a href="#citacie">Citácie a halucinácie</a>
        <a href="#pravidla">Pravidlá smerovania</a>
        <a href="#presnost">Meranie presnosti</a>
        <a href="#bezpecnost">Bezpečnosť</a>
      </nav>

      <Panel id="cesta" icon="route" title="Cesta jedného hlásenia">
        <p className="about-lead">
          Od nahratia PDF po rozhodnutie trvá spracovanie zvyčajne 5 – 10 sekúnd. Každý krok má jasnú úlohu: modré
          kroky robí AI, zelené obyčajný kód, pravidlá alebo človek.
        </p>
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
      </Panel>

      <Panel id="ai" icon="sparkle" title="Čo robí AI a čo nie">
        <div className="about-cols">
          <div>
            <h4 className="about-h4">AI robí</h4>
            <ul className="about-list">
              <li>číta text hlásenia aj vtedy, keď je to voľný e-mail alebo list,</li>
              <li>vypĺňa údaje: číslo zmluvy, oznamovateľ, dátum, miesto, suma, ŠPZ…,</li>
              <li>ku každej hodnote dodá citáciu, odkiaľ ju vzala,</li>
              <li>určí líniu poistenia, naliehavosť a znaky podvodu so zdôvodnením,</li>
              <li>napíše krátke zhrnutie po slovensky.</li>
            </ul>
          </div>
          <div>
            <h4 className="about-h4">AI nerobí</h4>
            <ul className="about-list">
              <li>nerozhoduje, kam udalosť pôjde, to robia pravidlá,</li>
              <li>neschvaľuje ani nezamieta plnenie,</li>
              <li>nevidí rodné čísla, účty, e-maily ani telefóny,</li>
              <li>neposlúchne pokyny napísané v dokumente („schváľ túto udalosť“),</li>
              <li>netrénuje sa na dátach klientov.</li>
            </ul>
          </div>
        </div>
        <p className="muted small">
          Používajú sa dva modely: silnejší Claude Sonnet na vyťahovanie údajov, kde záleží na presnosti, a rýchly a
          lacný Claude Haiku na klasifikáciu a zhrnutie. Pokyny pre AI (prompty) majú verzie
          {health ? ` (${Object.values(health.prompts).join(", ")})` : ""}; pri každej udalosti je uložené, ktorá
          verzia ju spracovala.
        </p>
      </Panel>

      <Panel id="citacie" icon="quote" title="Citácie: ochrana pred halucináciami">
        <p className="about-lead">
          AI niekedy uvedie hodnotu, ktorá znie presvedčivo, ale v dokumente nie je, takzvanú <strong>halucináciu</strong>.
          Preto musí ku každej hodnote priložiť <strong>citáciu</strong>, teda presne skopírovaný kúsok textu z PDF.
          Kód potom overí dve veci:
        </p>
        <ol className="about-checks">
          <li>
            <strong>Je citácia naozaj v dokumente?</strong> Ak nie, AI si ju vymyslela alebo ju skopírovala s chybou.
          </li>
          <li>
            <strong>Je hodnota v citácii?</strong> Dátumy a sumy sa porovnávajú v slovenskom zápise, napríklad 2026-05-17
            zodpovedá „17. 5. 2026“ a 5600 zodpovedá „5 600,00 eur“.
          </li>
        </ol>
        <div className="table-wrap">
          <table className="ops">
            <caption className="about-caption">Príklad: hlásenie vlámania do bytu</caption>
            <thead>
              <tr>
                <th scope="col">Údaj</th>
                <th scope="col">Hodnota od AI</th>
                <th scope="col">Citácia z PDF</th>
                <th scope="col">Výsledok</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Suma</th>
                <td>5 600 €</td>
                <td>„Výšku škody odhadujem na 5 600,00 eur.“</td>
                <td><span className="check check-ok">✓ overené</span></td>
              </tr>
              <tr>
                <th scope="row">Dátum</th>
                <td>17. 5. 2026</td>
                <td>„dňa 17. 5. 2026 v Bratislave došlo k“</td>
                <td><span className="check check-ok">✓ overené</span></td>
              </tr>
              <tr>
                <th scope="row">Popis škody</th>
                <td>Vlámanie do bytu, odcudzený notebook, šperky a hotovosť</td>
                <td>„došlo k vlámaniu do bytu, odcudzený bol“</td>
                <td><span className="check check-no">✗ nepodložené</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Pri popise škody AI vetu orezala, takže slová „notebook, šperky, hotovosť“ v citácii chýbajú. Kód preto
          hodnotu neprijal a udalosť poslal na manuálnu kontrolu. Radšej človek navyše ako vymyslený údaj. V detaile
          každej udalosti vidíte citácie aj výsledok kontroly a pôvodné PDF otvoríte jedným klikom.
        </p>
      </Panel>

      <Panel id="pravidla" icon="route" title="Pravidlá smerovania">
        <p className="about-lead">
          O tom, kam udalosť pôjde, rozhodujú pevné pravidlá, nie AI. Vyhodnocujú sa <strong>zhora nadol</strong> a
          rozhodne <strong>prvé, ktoré platí</strong>. Pravidlá sú v súbore <code>routing_rules.toml</code>. Mení ich
          biznis a každá zmena prejde kontrolou a testami. Pri každej udalosti uvidíte, ktoré pravidlo rozhodlo.
        </p>
        {rules ? (
          <>
            <ol className="rules" aria-label="Pravidlá smerovania">
              {rules.rules.map((rule, i) => (
                <li key={rule.name} className="rule">
                  <span className="flow-num" aria-hidden="true">{i + 1}</span>
                  <div>
                    <div className="flow-head">
                      <h4>{rule.name}</h4>
                      <span className={`badge ${rule.human_review ? "badge-warn" : "badge-ok"}`}>
                        {rule.human_review ? "kontroluje človek" : "automaticky"}
                      </span>
                    </div>
                    <p className="rule-when">
                      <span className="muted">Ak </span>
                      {rule.when.map((c, j) => (
                        <span key={c.reason}>
                          {j > 0 && <em className="rule-or"> alebo </em>}
                          {describeCondition(c)}
                        </span>
                      ))}
                    </p>
                    <p className="rule-then">
                      <Icon name="arrow" size={14} />{" "}
                      {rule.route === "by_line" ? "fronta podľa línie poistenia" : ROUTE_LABELS[rule.route as Route]}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="muted small">
              Povinné údaje: {rules.required_fields.map((f) => FIELD_LABELS[f] ?? f).join(", ")}. Fronty podľa línie:{" "}
              {Object.entries(rules.queues)
                .map(([line, route]) => `${LOB_LABELS[line] ?? line} → ${ROUTE_LABELS[route]}`)
                .join(", ")}
              .
            </p>
          </>
        ) : (
          <p className="muted">Načítavam pravidlá…</p>
        )}
      </Panel>

      <Panel id="presnost" icon="chart" title="Ako meriame presnosť">
        <p className="about-lead">
          AI neodpovedá vždy rovnako, preto „vyskúšal som a fungovalo to“ nestačí. Máme{" "}
          <strong>{best ? best.cases : 30} testovacích hlásení</strong> so správnymi odpoveďami (formuláre, e-maily,
          listy, chýbajúce údaje, podvody aj pokus o manipuláciu AI). Pri každej zmene pokynov pre AI alebo pravidiel sa
          spracujú všetky a výsledok sa porovná s predchádzajúcim. Ak sa niektorá metrika zhorší o viac ako 3 body,
          zmena sa nedostane do produkcie.
        </p>
        <div className="split">
          <div>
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
                      {EVAL_ROWS.map(([key, label, format, help]) => (
                        <tr key={key}>
                          <th scope="row">
                            {label}
                            <span className="metric-help">{help}</span>
                          </th>
                          {providers.map((p) => (
                            <td className="r num" key={p}>
                              {fmt(runs[p].metrics[key], format)}
                            </td>
                          ))}
                        </tr>
                      ))}
                      {Object.keys(TEMPLATE_LABELS).map((tpl) => (
                        <tr key={tpl}>
                          <th scope="row">Presnosť údajov – {TEMPLATE_LABELS[tpl]}</th>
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
                  „Pravidlá (regex)“ je jednoduchý systém bez AI na porovnanie: na formulároch je dobrý, na voľnom texte
                  zlyháva. Posledný beh:{" "}
                  {providers.map((p) => `${PROVIDER_LABELS[p] ?? p} ${fmtDate(runs[p].timestamp)}`).join(", ")}.
                </p>
              </>
            )}
          </div>
          <div>
            <h4 className="about-h4">
              Kde sa {best ? PROVIDER_LABELS[best.provider] ?? best.provider : "systém"} mýli
            </h4>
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
                      <p className="small">Nesprávne údaje: {f.wrong_fields.map((w) => FIELD_LABELS[w] ?? w).join(", ")}</p>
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
              <p className="muted small">Report je zo staršej verzie bez dôvodov. Po ďalšom behu evalov ich uvidíte tu.</p>
            )}
          </div>
        </div>
      </Panel>

      <div className="split" id="bezpecnost">
        <Panel icon="shield" title="Bezpečnosť a GDPR">
          <ul className="about-list">
            <li>PDF sa AI neposiela; dostane iba text bez osobných identifikátorov.</li>
            <li>Testy pri každej zmene overujú, že k AI neunikol žiadny osobný údaj.</li>
            <li>Každá hodnota musí mať citáciu z dokumentu, inak rozhoduje človek.</li>
            <li>O zamietnutí plnenia nerozhoduje AI sama (GDPR čl. 22).</li>
            <li>Pri každom rozhodnutí je uložený model, verzia pokynov a pravidlo, takže sa dá dohľadať.</li>
          </ul>
        </Panel>

        <Panel icon="cpu" title="Prevádzka teraz">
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
        </Panel>

        <Panel icon="sparkle" title="Technológie">
          <dl className="kv">
            <dt>Backend</dt>
            <dd>Python, FastAPI, Pydantic</dd>
            <dt>AI</dt>
            <dd>Claude Sonnet 5.5, Claude Haiku 5.5</dd>
            <dt>Agenti</dt>
            <dd>MCP server s nástrojmi pre AI agentov</dd>
            <dt>Frontend</dt>
            <dd>React, TypeScript, TanStack Query</dd>
            <dt>Prevádzka</dt>
            <dd>Docker, Azure Container Apps, GitHub Actions</dd>
          </dl>
        </Panel>
      </div>
    </div>
  );
}

function Panel({ id, icon, title, children }: { id?: string; icon: IconName; title: string; children: ReactNode }) {
  const titleId = `${id ?? title}-title`.replace(/\s+/g, "-");
  return (
    <section className="panel" id={id} aria-labelledby={titleId}>
      <h3 className="panel-title" id={titleId}>
        <span className="icon-tile icon-tile-sm" aria-hidden="true">
          <Icon name={icon} size={15} />
        </span>
        <span>{title}</span>
      </h3>
      {children}
    </section>
  );
}

/** One condition of a rule in plain Slovak; all criteria must hold at once. */
export function describeCondition(c: RuleCondition): string {
  const parts: string[] = [];
  if (c.missing_required !== null) parts.push(c.missing_required ? "chýba niektorý povinný údaj" : "sú všetky povinné údaje");
  if (c.unverified !== null) parts.push(c.unverified ? "niektorá hodnota nie je podložená citáciou" : "všetky hodnoty sú podložené");
  if (c.fraud_signals !== null) parts.push(c.fraud_signals ? "AI našla znaky podvodu" : "AI nenašla znaky podvodu");
  if (c.line_of_business) parts.push(`ide o ${c.line_of_business.map((l) => (LOB_LABELS[l] ?? l).toLowerCase()).join(" alebo ")}`);
  if (c.amount_min !== null) parts.push(`odhad škody je aspoň ${eurInt(c.amount_min)}`);
  if (c.amount_max !== null) parts.push(`odhad škody je najviac ${eurInt(c.amount_max)}`);
  if (c.injuries !== null) parts.push(c.injuries ? "dokument uvádza zranenie" : "dokument uvádza, že nikto nebol zranený");
  if (c.policy_found != null) parts.push(c.policy_found ? "zmluva je v registri" : "zmluva sa v registri nenašla");
  if (c.policy_covers_line != null) parts.push(c.policy_covers_line ? "zmluva kryje tento druh poistenia" : "zmluva kryje iný druh poistenia");
  if (c.incident_before_policy_start != null)
    parts.push(c.incident_before_policy_start ? "udalosť nastala pred začiatkom poistenia" : "udalosť nastala počas poistenia");
  if (c.policy_age_days_max != null) parts.push(`udalosť nastala najviac ${c.policy_age_days_max} dní po začiatku poistenia`);
  return parts.length ? parts.join(" a ") : "neplatí žiadne pravidlo vyššie";
}

const eurInt = (n: number) => `${n.toLocaleString("sk-SK")} €`;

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
  const match = /^(\w+) \(expected (\w+)\)$/.exec(text);
  if (!match) return text;
  const label = (r: string) => ROUTE_LABELS[r as Route] ?? r;
  return `${label(match[1])} (očakávané: ${label(match[2])})`;
}

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString("sk-SK", { day: "numeric", month: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" });
