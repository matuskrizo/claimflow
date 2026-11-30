import { useState } from "react";
import { DEMO_DOCS, demoUrl } from "../demoDocs";
import { LOB_LABELS, ROUTE_LABELS } from "../labels";
import { Icon } from "./Icon";
import { useClaimUpload, useUploadBusy } from "./UploadPanel";

/** Header control: pick one of the demo PDFs and send it through the pipeline. */
export function DemoPicker({
  value,
  onChange,
  onProcessed,
}: {
  value: string;
  onChange: (id: string) => void;
  onProcessed: (id: string) => void;
}) {
  const upload = useClaimUpload(onProcessed);
  const busy = useUploadBusy();
  const [loadError, setLoadError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!value) return;
    setLoadError(null);
    const res = await fetch(demoUrl(value)).catch(() => null);
    if (!res?.ok) {
      setLoadError("Demo PDF sa nepodarilo načítať.");
      return;
    }
    const blob = await res.blob();
    upload.mutate(new File([blob], `${value}.pdf`, { type: "application/pdf" }));
  };

  const error = loadError ?? (upload.isError ? upload.error.message : null);

  return (
    <form className="demo-picker" onSubmit={submit}>
      <label htmlFor="demo-select" className="visually-hidden">
        Demo PDF
      </label>
      <select
        id="demo-select"
        aria-describedby="demo-info"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={busy}
      >
        <option value="">Vyberte demo PDF…</option>
        {DEMO_DOCS.map((d) => (
          <option key={d.id} value={d.id}>
            {d.id.slice(-2)} · {d.title}
          </option>
        ))}
      </select>
      <button type="submit" className="pill pill-dark" disabled={!value || busy}>
        {upload.isPending ? "Spracúvam…" : "Nahrať"}
        {!upload.isPending && <Icon name="upload" size={16} />}
      </button>
      <p className="visually-hidden" aria-live="polite">
        {upload.isPending ? "Spracúvam demo PDF…" : error ? `Chyba: ${error}` : ""}
      </p>
      {error && <p className="demo-error error">Chyba: {error}</p>}
    </form>
  );
}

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
          Ukážkové prostredie. Vyberte vpravo hore jedno z {DEMO_DOCS.length} demo PDF a nahrajte ho – prejde celým
          spracovaním (extrakcia, overenie, klasifikácia, smerovanie). Osoby, firmy a čísla v dokumentoch sú vymyslené.
        </p>
      )}
    </aside>
  );
}
