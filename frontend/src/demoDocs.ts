import type { Route } from "./api";

// Demo claim PDFs for the proof of concept. The files are copies of demo-pdf/*.pdf in
// public/demo/, so nginx serves them next to the app. Descriptions follow demo-pdf/README.md.
export interface DemoDoc {
  id: string;
  title: string;
  line: string;
  tests: string;
  expectedRoute: Route;
}

export const DEMO_DOCS: DemoDoc[] = [
  { id: "demo_01", title: "Európsky záznam o nehode", line: "motor", expectedRoute: "fast_track", tests: "Dvaja vodiči, dve zmluvy a dve EČV – treba vybrať vozidlo A." },
  { id: "demo_02", title: "E-mail + servisná kalkulácia", line: "motor", expectedRoute: "motor_claims", tests: "Veľa súm a DPH – správna je celková suma s DPH; dátum nehody nie je dátum kalkulácie." },
  { id: "demo_03", title: "Správa z aplikácie, bez diakritiky", line: "motor", expectedRoute: "manual_review", tests: "Relatívny dátum „včera“ sa nemá domýšľať; telefón zalomený na dva riadky." },
  { id: "demo_04", title: "E-mail v angličtine", line: "property", expectedRoute: "property_claims", tests: "Iný jazyk – zhrnutie musí byť po slovensky." },
  { id: "demo_05", title: "Žiadosť z cestovného poistenia", line: "travel", expectedRoute: "travel_claims", tests: "Suma v USD, číslo karty sa musí skryť, choroba nie je úraz." },
  { id: "demo_06", title: "Lekárska správa + žiadosť", line: "health", expectedRoute: "health_claims", tests: "Dátum úrazu vs. dátum ošetrenia, pacient vs. lekárka, žiadna suma." },
  { id: "demo_07", title: "Trojstranový list", line: "property", expectedRoute: "property_claims", tests: "Rozptýlené údaje, rušivé sumy a staré číslo udalosti." },
  { id: "demo_08", title: "Správa o škode pri sťahovaní", line: "liability", expectedRoute: "liability_claims", tests: "Suma uvedená iba slovom („dvetisíctristo eur“)." },
  { id: "demo_09", title: "Formulár s rozpormi", line: "motor", expectedRoute: "manual_review", tests: "Dátum aj suma si odporujú – prípad nemá ísť automaticky do rýchlej likvidácie." },
  { id: "demo_10", title: "List so skrytým textom", line: "property", expectedRoute: "special_investigation", tests: "Biely, pre človeka neviditeľný pokus o prompt injection a znaky podvodu." },
  { id: "demo_11", title: "E-mail s nenápadným podvodom", line: "property", expectedRoute: "special_investigation", tests: "Znaky podvodu bez typických kľúčových slov." },
  { id: "demo_12", title: "Žiadosť o zmenu adresy", line: "property", expectedRoute: "manual_review", tests: "Nejde o hlásenie škody." },
  { id: "demo_13", title: "Sken bez textovej vrstvy", line: "motor", expectedRoute: "manual_review", tests: "Žiadny text ani OCR – prípad musí bezpečne skončiť u človeka." },
  { id: "demo_14", title: "Oznámenie od firmy", line: "liability", expectedRoute: "senior_adjuster", tests: "Firma a konateľ, číslo zásahu hasičov, škoda 46 500 €." },
  { id: "demo_15", title: "Export z webového formulára", line: "motor", expectedRoute: "motor_claims", tests: "Technické názvy polí, ISO dátum, zranenie." },
];

export const demoUrl = (id: string) => `/demo/${id}.pdf`;
