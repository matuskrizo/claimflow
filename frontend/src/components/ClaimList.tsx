import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { eur, ROUTE_LABELS } from "../labels";
import { RouteBadge } from "./RouteBadge";

interface Props {
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function ClaimList({ selectedId, onSelect }: Props) {
  const { data, isLoading, isError } = useQuery({ queryKey: ["claims"], queryFn: api.listClaims });

  return (
    <div className="card">
      <h2>Spracované udalosti</h2>
      {isLoading && <p>Načítavam…</p>}
      {isError && <p className="error">Zoznam sa nepodarilo načítať.</p>}
      {data && data.length === 0 && <p className="empty">Zatiaľ žiadne udalosti.</p>}
      <ul className="claim-list">
        {data?.map((c) => (
          <li key={c.id}>
            <button
              className={c.id === selectedId ? "selected" : undefined}
              aria-current={c.id === selectedId ? "true" : undefined}
              onClick={() => onSelect(c.id)}
            >
              <span className="claim-name">{c.claimant_name ?? c.filename}</span>
              <span className="claim-meta">
                {eur(c.estimated_amount)} · {new Date(c.created_at).toLocaleString("sk-SK")}
              </span>
              {c.route && <RouteBadge route={c.route} label={ROUTE_LABELS[c.route]} />}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
