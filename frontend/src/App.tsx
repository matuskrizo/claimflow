import { useState } from "react";
import { ClaimDetail } from "./components/ClaimDetail";
import { ClaimList } from "./components/ClaimList";
import { MetricsPanel } from "./components/MetricsPanel";
import { UploadPanel } from "./components/UploadPanel";

type View = "claims" | "metrics";

export default function App() {
  const [view, setView] = useState<View>("claims");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  return (
    <>
      <a className="skip-link" href="#main">
        Preskočiť na obsah
      </a>
      <header className="app-header">
        <h1>ClaimFlow</h1>
        <p className="tagline">AI spracovanie hlásení poistných udalostí</p>
        <nav aria-label="Hlavná navigácia">
          <button aria-current={view === "claims" ? "page" : undefined} onClick={() => setView("claims")}>
            Udalosti
          </button>
          <button aria-current={view === "metrics" ? "page" : undefined} onClick={() => setView("metrics")}>
            Metriky
          </button>
        </nav>
      </header>

      <main id="main">
        {view === "metrics" ? (
          <MetricsPanel />
        ) : (
          <div className="layout">
            <aside>
              <UploadPanel onProcessed={setSelectedId} />
              <ClaimList selectedId={selectedId} onSelect={setSelectedId} />
            </aside>
            <section aria-label="Detail udalosti">
              {selectedId ? (
                <ClaimDetail id={selectedId} />
              ) : (
                <p className="empty">Nahrajte PDF hlásenie alebo vyberte udalosť zo zoznamu.</p>
              )}
            </section>
          </div>
        )}
      </main>
    </>
  );
}
