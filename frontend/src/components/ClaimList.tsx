import { useQuery } from "@tanstack/react-query";
import { api, type ClaimListItem } from "../api";
import { eur, ROUTE_LABELS } from "../labels";
import { Icon } from "./Icon";
import { RouteBadge, routeTone } from "./RouteBadge";

export type Filter = "all" | "review" | "fraud" | "fast" | "done";

const FILTERS: { id: Filter; label: string; test: (c: ClaimListItem) => boolean }[] = [
  { id: "all", label: "Všetky", test: () => true },
  { id: "review", label: "Na kontrolu", test: (c) => c.needs_review && !c.reviewed },
  { id: "fraud", label: "Podozrenie z podvodu", test: (c) => c.route === "special_investigation" },
  { id: "fast", label: "Rýchla likvidácia", test: (c) => c.route === "fast_track" },
  { id: "done", label: "Skontrolované", test: (c) => c.reviewed },
];

const matches = (c: ClaimListItem, filter: Filter, search: string) => {
  const q = search.trim().toLowerCase();
  const text = `${c.claimant_name ?? ""} ${c.filename}`.toLowerCase();
  return FILTERS.find((f) => f.id === filter)!.test(c) && (!q || text.includes(q));
};

const shortDate = (iso: string) =>
  new Date(iso).toLocaleString("sk-SK", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });

interface ToolbarProps {
  filter: Filter;
  onFilter: (f: Filter) => void;
  search: string;
  onSearch: (s: string) => void;
}

export function ClaimToolbar({ filter, onFilter, search, onSearch }: ToolbarProps) {
  const { data } = useQuery({ queryKey: ["claims"], queryFn: api.listClaims });
  const visible = data?.filter((c) => matches(c, filter, search)).length ?? 0;

  return (
    <div className="toolbar">
      <div className="filters" role="group" aria-label="Filter udalostí">
        {FILTERS.map((f) => (
          <button key={f.id} aria-pressed={filter === f.id} onClick={() => onFilter(f.id)}>
            {f.label}
            <span className="count">{data?.filter(f.test).length ?? 0}</span>
          </button>
        ))}
      </div>
      <span className="toolbar-total">
        {visible} z {data?.length ?? 0} udalostí
      </span>
      <label className="search">
        <Icon name="search" size={16} />
        <span className="visually-hidden">Hľadať udalosť</span>
        <input type="search" placeholder="Hľadať meno alebo súbor" value={search} onChange={(e) => onSearch(e.target.value)} />
      </label>
    </div>
  );
}

interface Props {
  selectedId: string | null;
  onSelect: (id: string) => void;
  filter?: Filter;
  search?: string;
}

export function ClaimList({ selectedId, onSelect, filter = "all", search = "" }: Props) {
  const { data, isLoading, isError } = useQuery({ queryKey: ["claims"], queryFn: api.listClaims });
  const items = data?.filter((c) => matches(c, filter, search));

  return (
    <div className="queue">
      <h2 className="visually-hidden">Spracované udalosti</h2>
      {isLoading && <p className="muted pad">Načítavam…</p>}
      {isError && <p className="error pad">Zoznam sa nepodarilo načítať.</p>}
      {data && data.length === 0 && <p className="empty pad">Zatiaľ žiadne udalosti. Nahrajte prvé PDF hlásenie.</p>}
      {data && data.length > 0 && items?.length === 0 && (
        <p className="empty pad">Žiadna udalosť nezodpovedá filtru.</p>
      )}
      <ul className="claim-list">
        {items?.map((c) => (
          <li key={c.id}>
            <button
              className={`claim-item tone-${routeTone(c.route)}${c.id === selectedId ? " selected" : ""}`}
              aria-current={c.id === selectedId ? "true" : undefined}
              onClick={() => onSelect(c.id)}
            >
              <span className="claim-avatar" aria-hidden="true">
                {initials(c.claimant_name ?? c.filename)}
              </span>
              <span className="claim-body">
                <span className="claim-row">
                  <span className="claim-name">{c.claimant_name ?? c.filename}</span>
                  <span className="claim-amount">{eur(c.estimated_amount)}</span>
                </span>
                <span className="claim-row">
                  {c.route ? <RouteBadge route={c.route} label={ROUTE_LABELS[c.route]} /> : <span />}
                  <span className="claim-meta">
                    {c.reviewed && (
                      <span className="claim-reviewed" title="Skontrolované likvidátorom">
                        <Icon name="check" size={14} label="Skontrolované" />
                      </span>
                    )}
                    <time dateTime={c.created_at}>{shortDate(c.created_at)}</time>
                  </span>
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
