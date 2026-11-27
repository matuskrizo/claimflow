import type { Route } from "../api";

export type Tone = "ok" | "info" | "warn" | "danger";

export const ROUTE_TONE: Record<Route, Tone> = {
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

export const routeTone = (route: Route | null | undefined): Tone => (route ? ROUTE_TONE[route] ?? "info" : "info");

export function RouteBadge({ route, label, size }: { route: Route; label: string; size?: "lg" }) {
  return <span className={`badge badge-${routeTone(route)}${size === "lg" ? " badge-lg" : ""}`}>{label}</span>;
}
