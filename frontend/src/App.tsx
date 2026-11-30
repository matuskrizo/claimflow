import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "./api";
import { AboutPanel } from "./components/AboutPanel";
import { ClaimDetail } from "./components/ClaimDetail";
import { ClaimList, ClaimToolbar, type Filter } from "./components/ClaimList";
import { DemoInfo } from "./components/DemoInfo";
import { Icon } from "./components/Icon";
import { MetricsPanel } from "./components/MetricsPanel";
import { UploadPanel } from "./components/UploadPanel";
import { usd } from "./labels";
import { readUrlState, urlFor, type View } from "./url";

export default function App() {
  // View and selected claim mirror the URL, so a case can be shared as a link (?udalost=<id>).
  const [view, setViewState] = useState<View>(() => readUrlState(window.location.search).view);
  const [selectedId, setSelectedState] = useState<string | null>(() => readUrlState(window.location.search).claimId);

  useEffect(() => {
    const onPopState = () => {
      const state = readUrlState(window.location.search);
      setViewState(state.view);
      setSelectedState(state.claimId);
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = (next: { view: View; claimId: string | null }) => {
    setViewState(next.view);
    setSelectedState(next.claimId);
    const url = urlFor(next);
    if (url !== window.location.pathname + window.location.search) window.history.pushState(null, "", url);
  };
  const setView = (next: View) => navigate({ view: next, claimId: next === "claims" ? selectedId : null });
  const setSelectedId = (id: string | null) => navigate({ view: "claims", claimId: id });
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [demoId, setDemoId] = useState("");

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
          <button aria-current={view === "about" ? "page" : undefined} onClick={() => setView("about")}>
            Ako to funguje
          </button>
        </nav>
        {view !== "claims" && (
          <button className="pill pill-dark" onClick={() => setView("claims")}>
            Späť na udalosti <Icon name="arrow" size={16} />
          </button>
        )}
      </header>

      <main id="main">
        {view === "about" ? (
          <AboutPanel onShowMetrics={() => setView("metrics")} />
        ) : view === "metrics" ? (
          <MetricsPanel />
        ) : (
          <>
            <DemoInfo demoId={demoId} />
            <Overview demoId={demoId} onDemoChange={setDemoId} onProcessed={setSelectedId} onFilter={setFilter} />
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

function Overview({
  demoId,
  onDemoChange,
  onProcessed,
  onFilter,
}: {
  demoId: string;
  onDemoChange: (id: string) => void;
  onProcessed: (id: string) => void;
  onFilter: (f: Filter) => void;
}) {
  const claims = useQuery({ queryKey: ["claims"], queryFn: api.listClaims });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const total = claims.data?.length ?? 0;
  const waiting = claims.data?.filter((c) => c.needs_review && !c.reviewed).length ?? 0;
  const fraud = claims.data?.filter((c) => c.route === "special_investigation" && !c.reviewed).length ?? 0;
  const auto = metrics.data?.human_review_rate == null ? null : 1 - metrics.data.human_review_rate;
  const today = new Date().toLocaleDateString("sk-SK", { weekday: "long", day: "numeric", month: "long" });

  return (
    <section className="overview" aria-labelledby="overview-title">
      <div className="overview-title">
        <p className="overview-date">{today}</p>
        <h2 id="overview-title">Pracovný rad</h2>
        <p className="overview-sub">
          {waiting === 0 ? "Všetko skontrolované." : `${waiting} ${waiting === 1 ? "udalosť čaká" : waiting < 5 ? "udalosti čakajú" : "udalostí čaká"} na vašu kontrolu.`}
        </p>
      </div>

      <div className="kpis" role="group" aria-label="Prehľad">
        <button className="kpi kpi-action" onClick={() => onFilter("review")}>
          <span className="kpi-label">Na kontrolu</span>
          <span className="kpi-value">{waiting}</span>
          <span className="kpi-link">Zobraziť <Icon name="arrow" size={13} /></span>
        </button>
        <button className={`kpi kpi-action${fraud > 0 ? " kpi-danger" : ""}`} onClick={() => onFilter("fraud")}>
          <span className="kpi-label">Podozrenie z podvodu</span>
          <span className="kpi-value">{fraud}</span>
          <span className="kpi-link">Zobraziť <Icon name="arrow" size={13} /></span>
        </button>
        <div className="kpi">
          <span className="kpi-label">Spracované</span>
          <span className="kpi-value">{total}</span>
          <span className="kpi-note">{auto == null ? "–" : `${Math.round(auto * 100)} % bez zásahu`}</span>
        </div>
        <div className="kpi">
          <span className="kpi-label">Cena / udalosť</span>
          <span className="kpi-value">{metrics.data?.avg_cost_per_claim_usd == null ? "–" : usd(metrics.data.avg_cost_per_claim_usd)}</span>
          <span className="kpi-note">priemer volaní modelu</span>
        </div>
      </div>

      <UploadPanel demoId={demoId} onDemoChange={onDemoChange} onProcessed={onProcessed} />
    </section>
  );
}

function EmptyDetail() {
  return (
    <div className="empty-detail">
      <span className="empty-icon" aria-hidden="true">
        <Icon name="inbox" size={26} />
      </span>
      <h2>Vyberte udalosť zo zoznamu</h2>
      <p>Zobrazí sa návrh smerovania, dôvody, extrahované údaje s citáciami a formulár na potvrdenie.</p>
    </div>
  );
}
