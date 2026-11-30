import { useIsMutating, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Icon } from "./Icon";

const STEPS = ["Extrakcia", "Overenie", "Klasifikácia", "Smerovanie"];
const UPLOAD_KEY = ["upload"];

/** Upload a claim PDF, refresh the queue and metrics, then open the processed claim. */
export function useClaimUpload(onProcessed: (id: string) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationKey: UPLOAD_KEY,
    mutationFn: api.uploadClaim,
    onSuccess: (claim) => {
      queryClient.setQueryData(["claim", claim.id], claim);
      queryClient.invalidateQueries({ queryKey: ["claims"] });
      queryClient.invalidateQueries({ queryKey: ["metrics"] });
      onProcessed(claim.id);
    },
  });
}

/** True while any claim upload is running (upload card or demo picker). */
export const useUploadBusy = () => useIsMutating({ mutationKey: UPLOAD_KEY }) > 0;

export function UploadPanel({ onProcessed }: { onProcessed: (id: string) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [step, setStep] = useState(0);
  const upload = useClaimUpload(onProcessed);
  // Any upload (this card or the demo picker in the header) shows its progress here.
  const busy = useUploadBusy();

  // The API answers once at the end; walk the steps so the wait reads as progress.
  useEffect(() => {
    if (!busy) {
      setStep(0);
      return;
    }
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1800);
    return () => clearInterval(t);
  }, [busy]);

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0];
    if (file) upload.mutate(file);
  };

  return (
    <div
      className={`upload-card${dragging ? " dragging" : ""}${busy ? " busy" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFiles(e.dataTransfer.files);
      }}
    >
      <span className="icon-tile" aria-hidden="true">
        <Icon name="upload" size={18} />
      </span>
      <div className="upload-text">
        <h2>Nové hlásenie</h2>
        {busy ? (
          <ol className="upload-steps" aria-hidden="true">
            {STEPS.map((s, i) => (
              <li key={s} className={i === step ? "active" : i < step ? "done" : undefined}>
                {s}
              </li>
            ))}
          </ol>
        ) : (
          <span>Pretiahnite vlastné PDF sem alebo vyberte súbor</span>
        )}
      </div>
      <input
        id="claim-file"
        className="visually-hidden"
        ref={inputRef}
        type="file"
        accept="application/pdf"
        disabled={busy}
        onChange={(e) => {
          handleFiles(e.target.files);
          if (inputRef.current) inputRef.current.value = "";
        }}
      />
      <label htmlFor="claim-file" className="pill pill-blue">
        {busy ? "Spracúvam…" : "Vybrať súbor"}
      </label>

      {/* aria-live announces progress and errors to screen-reader users */}
      <p className="status" aria-live="polite">
        {busy && <span className="visually-hidden">Spracúvam dokument: {STEPS[step].toLowerCase()}…</span>}
        {upload.isError && <span className="error">Chyba: {upload.error.message}</span>}
      </p>
    </div>
  );
}
