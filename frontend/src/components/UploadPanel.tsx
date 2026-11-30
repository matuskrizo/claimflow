import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { DEMO_DOCS, demoUrl } from "../demoDocs";
import { Icon } from "./Icon";

const STEPS = ["Extrakcia", "Overenie", "Klasifikácia", "Smerovanie"];

/**
 * "Nové hlásenie" card. The POC is driven by demo PDFs: pick one and upload it.
 * Own PDFs still work through the small link or drag and drop.
 */
export function UploadPanel({
  demoId,
  onDemoChange,
  onProcessed,
}: {
  demoId: string;
  onDemoChange: (id: string) => void;
  onProcessed: (id: string) => void;
}) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [step, setStep] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  const upload = useMutation({
    mutationFn: api.uploadClaim,
    onSuccess: (claim) => {
      queryClient.setQueryData(["claim", claim.id], claim);
      queryClient.invalidateQueries({ queryKey: ["claims"] });
      queryClient.invalidateQueries({ queryKey: ["metrics"] });
      onProcessed(claim.id);
    },
  });
  const busy = upload.isPending;

  // The API answers once at the end; walk the steps so the wait reads as progress.
  useEffect(() => {
    if (!busy) {
      setStep(0);
      return;
    }
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1800);
    return () => clearInterval(t);
  }, [busy]);

  const uploadFile = (file: File | undefined) => {
    if (!file) return;
    setLoadError(null);
    upload.mutate(file);
  };

  const uploadDemo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!demoId) return;
    setLoadError(null);
    const res = await fetch(demoUrl(demoId)).catch(() => null);
    if (!res?.ok) {
      setLoadError("Demo PDF sa nepodarilo načítať.");
      return;
    }
    const blob = await res.blob();
    upload.mutate(new File([blob], `${demoId}.pdf`, { type: "application/pdf" }));
  };

  const error = loadError ?? (upload.isError ? upload.error.message : null);

  return (
    <form
      className={`upload-card${dragging ? " dragging" : ""}${busy ? " busy" : ""}`}
      onSubmit={uploadDemo}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        uploadFile(e.dataTransfer.files?.[0]);
      }}
    >
      <span className="icon-tile" aria-hidden="true">
        <Icon name="upload" size={18} />
      </span>
      <div className="upload-body">
        <h2>
          <label htmlFor="demo-select">Nové hlásenie</label>
        </h2>
        {busy ? (
          <ol className="upload-steps" aria-hidden="true">
            {STEPS.map((s, i) => (
              <li key={s} className={i === step ? "active" : i < step ? "done" : undefined}>
                {s}
              </li>
            ))}
          </ol>
        ) : (
          <select
            id="demo-select"
            aria-describedby="demo-info"
            value={demoId}
            onChange={(e) => onDemoChange(e.target.value)}
          >
            <option value="">Vyberte demo PDF…</option>
            {DEMO_DOCS.map((d) => (
              <option key={d.id} value={d.id}>
                {d.id.slice(-2)} · {d.title}
              </option>
            ))}
          </select>
        )}
        <div className="upload-actions">
          <button type="submit" className="pill pill-blue" disabled={!demoId || busy}>
            {busy ? "Spracúvam…" : "Nahrať"}
          </button>
          {!busy && (
            <label htmlFor="claim-file" className="upload-own">
              alebo nahrajte vlastné PDF
            </label>
          )}
        </div>
      </div>
      <input
        id="claim-file"
        className="visually-hidden"
        ref={inputRef}
        type="file"
        accept="application/pdf"
        disabled={busy}
        onChange={(e) => {
          uploadFile(e.target.files?.[0]);
          if (inputRef.current) inputRef.current.value = "";
        }}
      />

      {/* aria-live announces progress and errors to screen-reader users */}
      <p className="status" aria-live="polite">
        {busy && <span className="visually-hidden">Spracúvam dokument: {STEPS[step].toLowerCase()}…</span>}
        {error && <span className="error">Chyba: {error}</span>}
      </p>
    </form>
  );
}
