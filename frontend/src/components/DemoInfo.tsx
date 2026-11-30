import { DEMO_DOCS } from "../demoDocs";
import { LOB_LABELS, ROUTE_LABELS } from "../labels";
import { Icon } from "./Icon";

/** Explains that this is a proof of concept and what the chosen demo PDF tests. */
export function DemoInfo({ demoId }: { demoId: string }) {
  const doc = DEMO_DOCS.find((d) => d.id === demoId);
  return (
    <aside id="demo-info" className="demo-info" aria-label="Informácia o demo prostredí">
      <span className="demo-tag">POC</span>
      <Icon name="info" size={16} />
      {doc ? (
        <p>
          <strong>{doc.title}</strong> ({LOB_LABELS[doc.line] ?? doc.line}) – {doc.tests}{" "}
          <span className="demo-expected">
            Očakávaná trasa: <strong>{ROUTE_LABELS[doc.expectedRoute]}</strong>
          </span>
        </p>
      ) : (
        <p>
          Ukážkové prostredie. V karte „Nové hlásenie“ vyberte jedno z {DEMO_DOCS.length} demo PDF a nahrajte ho – prejde celým
          spracovaním (extrakcia, overenie, klasifikácia, smerovanie). Osoby, firmy a čísla v dokumentoch sú vymyslené.
        </p>
      )}
    </aside>
  );
}
