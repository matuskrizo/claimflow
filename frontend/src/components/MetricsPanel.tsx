import { useQuery } from "@tanstack/react-query";
import { api, type Route } from "../api";
import { ROUTE_LABELS, STEP_LABELS, usd } from "../labels";

export function MetricsPanel() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["metrics"],
    queryFn: api.metrics,
    refetchInterval: 15_000,
  });
  if (isLoading) return <p>Načítavam…</p>;
  if (isError || !data) return <p className="error">Metriky sa nepodarilo načítať.</p>;

  const pct = (v: number | null) => (v == null ? "–" : `${Math.round(v * 100)} %`);

  return (
    <div className="metrics">
      <div className="tiles">
        <Tile label="Spracované udalosti" value={String(data.claims_total)} />
        <Tile label="Podiel na kontrolu človekom" value={pct(data.human_review_rate)} />
        <Tile label="Priemerná cena / udalosť" value={data.avg_cost_per_claim_usd == null ? "–" : usd(data.avg_cost_per_claim_usd)} />
        <Tile label="Neúspešné spracovania" value={String(data.failed_claims)} />
      </div>

      <section className="card">
        <h2>Udalosti podľa smerovania</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Smerovanie</th>
              <th scope="col">Počet</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(data.claims_by_route).map(([route, count]) => (
              <tr key={route}>
                <th scope="row">{ROUTE_LABELS[route as Route] ?? route}</th>
                <td>{count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Kroky pipeline</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Krok</th>
              <th scope="col">Volania</th>
              <th scope="col">Chybovosť</th>
              <th scope="col">Latencia p50</th>
              <th scope="col">Latencia p95</th>
              <th scope="col">Priem. cena</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(data.steps).map(([step, s]) => (
              <tr key={step}>
                <th scope="row">{STEP_LABELS[step] ?? step}</th>
                <td>{s.calls}</td>
                <td>{pct(s.error_rate)}</td>
                <td>{s.latency_p50_ms ?? "–"} ms</td>
                <td>{s.latency_p95_ms ?? "–"} ms</td>
                <td>{usd(s.avg_cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="tile">
      <span className="tile-value">{value}</span>
      <span className="tile-label">{label}</span>
    </div>
  );
}
