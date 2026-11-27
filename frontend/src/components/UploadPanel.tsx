import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Icon } from "./Icon";

const STEPS = ["Extrakcia", "Overenie", "Klasifikácia", "Smerovanie"];

export function UploadPanel({ onProcessed }: { onProcessed: (id: string) => void }) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [step, setStep] = useState(0);

  const upload = useMutation({
    mutationFn: api.uploadClaim,
    onSuccess: (claim) => {
      queryClient.setQueryData(["claim", claim.id], claim);
      queryClient.invalidateQueries({ queryKey: ["claims"] });
      queryClient.invalidateQueries({ queryKey: ["metrics"] });
      onProcessed(claim.id);
    },
  });

  // The API answers once at the end; walk the steps so the wait reads as progress.
  useEffect(() => {
    if (!upload.isPending) {
      setStep(0);
      return;
    }
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1800);
    return () => clearInterval(t);
  }, [upload.isPending]);

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0];
    if (file) upload.mutate(file);
  };

  return (
    <div
      className={`upload-card${dragging ? " dragging" : ""}${upload.isPending ? " busy" : ""}`}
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
        {upload.isPending ? (
          <ol className="upload-steps" aria-hidden="true">
            {STEPS.map((s, i) => (
              <li key={s} className={i === step ? "active" : i < step ? "done" : undefined}>
                {s}
              </li>
            ))}
          </ol>
        ) : (
          <span>Pretiahnite PDF sem alebo vyberte súbor</span>
        )}
      </div>
      <input
        id="claim-file"
        className="visually-hidden"
        ref={inputRef}
        type="file"
        accept="application/pdf"
        disabled={upload.isPending}
        onChange={(e) => {
          handleFiles(e.target.files);
          if (inputRef.current) inputRef.current.value = "";
        }}
      />
      <label htmlFor="claim-file" className="pill pill-blue">
        {upload.isPending ? "Spracúvam…" : "Vybrať súbor"}
      </label>

      {/* aria-live announces progress and errors to screen-reader users */}
      <p className="status" aria-live="polite">
        {upload.isPending && <span className="visually-hidden">Spracúvam dokument: {STEPS[step].toLowerCase()}…</span>}
        {upload.isError && <span className="error">Chyba: {upload.error.message}</span>}
      </p>
    </div>
  );
}
