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
      <section className="hero hero-metrics" aria-labelledby="metrics-title">
        <span className="hero-numeral" aria-hidden="true">
          {data.claims_total}
        </span>
        <div className="hero-copy">
          <span className="hero-chip">
            <span className="chip-icons" aria-hidden="true">
              <span><Icon name="chart" size={13} /></span>
            </span>
            Obnovuje sa každých 15 sekúnd
          </span>
          <h2 id="metrics-title">
            Prevádzka.
            <span>Rýchlosť, cena a kvalita.</span>
          </h2>
        </div>
        <dl className="hero-stats hero-stats-wide">
          <div>
            <dt>Spracované udalosti</dt>
            <dd>{data.claims_total}</dd>
          </div>
          <div>
            <dt>Podiel na kontrolu človekom</dt>
            <dd>{pct(data.human_review_rate)}</dd>
          </div>
          <div>
            <dt>Priemerná cena / udalosť</dt>
            <dd>{data.avg_cost_per_claim_usd == null ? "–" : usd(data.avg_cost_per_claim_usd)}</dd>
          </div>
          <div className={data.failed_claims > 0 ? "alert" : undefined}>
            <dt>Neúspešné spracovania</dt>
            <dd>{data.failed_claims}</dd>
          </div>
        </dl>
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
          <p className="muted small">Latencia p50 / p95 v sekundách. Celková cena: {usd(data.total_cost_usd)}</p>
        </section>
      </div>
    </div>
  );
}

const fmtMs = (ms: number | null) =>
  ms == null ? "–" : `${(ms / 1000).toLocaleString("sk-SK", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`;
