import { useQuery } from "@tanstack/react-query";
import { api, type Route } from "../api";
import { ROUTE_LABELS, STEP_LABELS, usd } from "../labels";
import { Icon } from "./Icon";
import { routeTone } from "./RouteBadge";

export function MetricsPanel() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["metrics"],
    queryFn: api.metrics,
    refetchInterval: 15_000,
  });
  if (isLoading) return <p className="muted">Načítavam…</p>;
  if (isError || !data) return <p className="error">Metriky sa nepodarilo načítať.</p>;

  const pct = (v: number | null) => (v == null ? "–" : `${Math.round(v * 100)} %`);
  const routes = Object.entries(data.claims_by_route).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...routes.map(([, n]) => n));

  return (
    <div className="metrics">
      <section className="overview overview-metrics" aria-labelledby="metrics-title">
        <div className="overview-title">
          <p className="overview-date">Obnovuje sa každých 15 sekúnd</p>
          <h2 id="metrics-title">Prevádzka</h2>
          <p className="overview-sub">Celková cena modelu: {usd(data.total_cost_usd)}</p>
        </div>
        <div className="kpis" role="group" aria-label="Prehľad prevádzky">
          <div className="kpi">
            <span className="kpi-label">Spracované udalosti</span>
            <span className="kpi-value">{data.claims_total}</span>
          </div>
          <div className="kpi">
            <span className="kpi-label">Na kontrolu človekom</span>
            <span className="kpi-value">{pct(data.human_review_rate)}</span>
          </div>
          <div className="kpi">
            <span className="kpi-label">Priemerná cena / udalosť</span>
            <span className="kpi-value">{data.avg_cost_per_claim_usd == null ? "–" : usd(data.avg_cost_per_claim_usd)}</span>
          </div>
          <div className={`kpi${data.failed_claims > 0 ? " kpi-danger" : ""}`}>
            <span className="kpi-label">Neúspešné spracovania</span>
            <span className="kpi-value">{data.failed_claims}</span>
          </div>
        </div>
      </section>

      <div className="split">
        <section className="panel">
          <h3 className="panel-title"><span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="route" size={15} /></span><span>Udalosti podľa smerovania</span></h3>
          {routes.length === 0 ? (
            <p className="empty">Zatiaľ žiadne dáta.</p>
          ) : (
            <table className="bars">
              <thead className="visually-hidden">
                <tr>
                  <th scope="col">Smerovanie</th>
                  <th scope="col">Počet</th>
                </tr>
              </thead>
              <tbody>
                {routes.map(([route, count]) => (
                  <tr key={route}>
                    <th scope="row">{ROUTE_LABELS[route as Route] ?? route}</th>
                    <td>
                      <span className="bar">
                        <span
                          className={`bar-fill tone-${routeTone(route as Route)}`}
                          style={{ width: `${(count / max) * 100}%` }}
                        />
                      </span>
                      <span className="num bar-value">{count}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="panel">
          <h3 className="panel-title"><span className="icon-tile icon-tile-sm" aria-hidden="true"><Icon name="cpu" size={15} /></span><span>Kroky spracovania</span></h3>
          <div className="table-wrap">
            <table className="ops">
              <thead>
                <tr>
                  <th scope="col">Krok</th>
                  <th scope="col" className="r">
                    Volania
                  </th>
                  <th scope="col" className="r">
                    Chybovosť
                  </th>
                  <th scope="col" className="r">
                    p50
                  </th>
                  <th scope="col" className="r">
                    p95
                  </th>
                  <th scope="col" className="r">
                    Priem. cena
                  </th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.steps).map(([step, s]) => (
                  <tr key={step}>
                    <th scope="row">{STEP_LABELS[step] ?? step}</th>
                    <td className="r num">{s.calls}</td>
                    <td className="r num">{pct(s.error_rate)}</td>
                    <td className="r num">{fmtMs(s.latency_p50_ms)}</td>
                    <td className="r num">{fmtMs(s.latency_p95_ms)}</td>
                    <td className="r num">{usd(s.avg_cost_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">Latencia p50 / p95 v sekundách.</p>
        </section>
      </div>
    </div>
  );
}

const fmtMs = (ms: number | null) =>
  ms == null ? "–" : `${(ms / 1000).toLocaleString("sk-SK", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`;
