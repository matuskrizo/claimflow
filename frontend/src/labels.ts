import type { Route } from "./api";

// UI is in Slovak - it is used by Slovak claims handlers.

export const ROUTE_LABELS: Record<Route, string> = {
  fast_track: "Rýchla likvidácia",
  motor_claims: "Motorové škody",
  property_claims: "Majetkové škody",
  liability_claims: "Zodpovednosť",
  travel_claims: "Cestovné poistenie",
  health_claims: "Úrazy a zdravie",
  senior_adjuster: "Senior likvidátor",
  special_investigation: "Vyšetrovanie podvodov",
  manual_review: "Manuálna kontrola",
};

export const LOB_LABELS: Record<string, string> = {
  motor: "Motorové vozidlá",
  property: "Majetok",
  liability: "Zodpovednosť",
  travel: "Cestovné",
  health: "Úrazové / zdravie",
};

export const URGENCY_LABELS: Record<string, string> = {
  low: "Nízka",
  normal: "Bežná",
  high: "Vysoká",
};

export const FIELD_LABELS: Record<string, string> = {
  policy_number: "Číslo zmluvy",
  claimant_name: "Oznamovateľ",
  incident_date: "Dátum udalosti",
  incident_location: "Miesto",
  damage_description: "Popis škody",
  estimated_amount: "Odhad škody",
  vehicle_registration: "ŠPZ",
  police_report_number: "Policajný záznam",
  injuries_reported: "Zranenia",
  third_party_involved: "Tretia strana",
};

export const STEP_LABELS: Record<string, string> = {
  extract: "Extrakcia údajov",
  classify: "Klasifikácia",
  summarize: "Zhrnutie",
};

export const eur = (n: number | null | undefined) =>
  n == null ? "–" : new Intl.NumberFormat("sk-SK", { style: "currency", currency: "EUR" }).format(n);

export const usd = (n: number) => `$${n.toFixed(4)}`;
