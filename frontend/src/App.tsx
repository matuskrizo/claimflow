import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "./api";
import { ClaimDetail } from "./components/ClaimDetail";
import { ClaimList, ClaimToolbar, type Filter } from "./components/ClaimList";
import { Icon } from "./components/Icon";
import { MetricsPanel } from "./components/MetricsPanel";
import { UploadPanel } from "./components/UploadPanel";
import { usd } from "./labels";

type View = "claims" | "metrics";

export default function App() {
  const [view, setView] = useState<View>("claims");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Preskočiť na obsah
      </a>
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M7 4h7l4 4v12H7z" />
              <path d="m10 13 2 2 3.5-4" />
            </svg>
          </span>
          <h1>ClaimFlow</h1>
        </div>
        <nav aria-label="Hlavná navigácia" className="nav">
          <button aria-current={view === "claims" ? "page" : undefined} onClick={() => setView("claims")}>
            Udalosti
          </button>
          <button aria-current={view === "metrics" ? "page" : undefined} onClick={() => setView("metrics")}>
            Metriky
          </button>
        </nav>
        {view === "claims" ? (
          <label htmlFor="claim-file" className="pill pill-dark">
            Nahrať PDF <Icon name="arrow" size={16} />
          </label>
        ) : (
          <button className="pill pill-dark" onClick={() => setView("claims")}>
            Späť na udalosti <Icon name="arrow" size={16} />
          </button>
        )}
      </header>

      <main id="main">
        {view === "metrics" ? (
          <MetricsPanel />
        ) : (
          <>
            <Hero onProcessed={setSelectedId} onShowMetrics={() => setView("metrics")} />
            <section className="workspace" aria-label="Udalosti">
              <ClaimToolbar filter={filter} onFilter={setFilter} search={search} onSearch={setSearch} />
              <div className="layout">
                <ClaimList selectedId={selectedId} onSelect={setSelectedId} filter={filter} search={search} />
                <section aria-label="Detail udalosti" className="detail-pane">
                  {selectedId ? <ClaimDetail id={selectedId} /> : <EmptyDetail />}
                </section>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}

function Hero({ onProcessed, onShowMetrics }: { onProcessed: (id: string) => void; onShowMetrics: () => void }) {
  const claims = useQuery({ queryKey: ["claims"], queryFn: api.listClaims });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const total = claims.data?.length ?? 0;
  const waiting = claims.data?.filter((c) => c.needs_review && !c.reviewed).length ?? 0;
  const auto = metrics.data?.human_review_rate == null ? null : 1 - metrics.data.human_review_rate;

  return (
    <section className="hero" aria-labelledby="hero-title">
      <span className="hero-numeral" aria-hidden="true">
        {total}
      </span>
      <div className="hero-copy">
        <span className="hero-chip">
          <span className="chip-icons" aria-hidden="true">
            <span><Icon name="file" size={13} /></span>
            <span><Icon name="quote" size={13} /></span>
            <span><Icon name="route" size={13} /></span>
          </span>
          AI agent pre likvidáciu škôd
        </span>
        <h2 id="hero-title">
          Hlásenia škôd.
          <span>Overené a nasmerované.</span>
        </h2>
        <p className="hero-lead">
          ClaimFlow prečíta PDF hlásenie, každý údaj doloží citáciou z dokumentu a navrhne, kam udalosť poslať.
          Posledné slovo má likvidátor.
        </p>
        <div className="hero-actions">
          <label htmlFor="claim-file" className="pill pill-light">
            Nahrať hlásenie <Icon name="arrow" size={16} />
          </label>
          <button className="pill pill-ghost" onClick={onShowMetrics}>
            Zobraziť metriky
          </button>
        </div>
        <dl className="hero-stats">
          <div>
            <dt>Spracované</dt>
            <dd>{total}</dd>
          </div>
          <div>
            <dt>Čaká na kontrolu</dt>
            <dd>{waiting}</dd>
          </div>
          <div>
            <dt>Automaticky</dt>
            <dd>{auto == null ? "–" : `${Math.round(auto * 100)} %`}</dd>
          </div>
          <div>
            <dt>Cena / udalosť</dt>
            <dd>{metrics.data?.avg_cost_per_claim_usd == null ? "–" : usd(metrics.data.avg_cost_per_claim_usd)}</dd>
          </div>
        </dl>
      </div>

      <div className="hero-visual">
        <span className="float-chip float-chip-top">
          <span className="float-icon"><Icon name="quote" size={15} /></span>
          <span><strong>Každý údaj</strong> s citáciou</span>
        </span>
        <UploadPanel onProcessed={onProcessed} />
        <span className="float-chip float-chip-bottom">
          <span className="float-icon float-icon-muted"><Icon name="shield" size={15} /></span>
          <span><strong>Osobné údaje</strong> skryté pred modelom</span>
        </span>
      </div>
    </section>
  );
}

function EmptyDetail() {
  return (
    <div className="empty-detail">
      <span className="empty-icon" aria-hidden="true">
        <Icon name="inbox" size={26} />
      </span>
      <h2>
        Vyberte udalosť
        <span>a skontrolujte návrh smerovania.</span>
      </h2>
      <p>Uvidíte rozhodnutie, dôvody, extrahované údaje s citáciami a formulár na potvrdenie.</p>
    </div>
  );
}
