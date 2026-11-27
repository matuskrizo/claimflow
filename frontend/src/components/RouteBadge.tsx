import type { Route } from "../api";

const TONE: Record<Route, "ok" | "info" | "warn" | "danger"> = {
  fast_track: "ok",
  motor_claims: "info",
  property_claims: "info",
  liability_claims: "info",
  travel_claims: "info",
  health_claims: "info",
  senior_adjuster: "warn",
  manual_review: "warn",
  special_investigation: "danger",
};

export function RouteBadge({ route, label }: { route: Route; label: string }) {
  return <span className={`badge badge-${TONE[route]}`}>{label}</span>;
}
