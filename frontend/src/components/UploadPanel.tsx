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
      <div className="upload-head">
        <span className="icon-tile">
          <Icon name="upload" size={18} />
        </span>
        <div>
          <span className="upload-kicker">Nové hlásenie</span>
          <h2>Pretiahnite PDF sem</h2>
        </div>
      </div>

      <div className="upload-drop" aria-hidden="true">
        <Icon name="file" size={28} />
        <span>{upload.isPending ? "Spracúvam dokument…" : "alebo vyberte súbor z počítača"}</span>
      </div>

      <div className="upload-steps-label">Postup spracovania</div>
      <ol className="segmented upload-steps">
        {STEPS.map((s, i) => (
          <li
            key={s}
            className={upload.isPending && i === step ? "active" : upload.isPending && i < step ? "done" : undefined}
          >
            {s}
          </li>
        ))}
      </ol>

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
      <label htmlFor="claim-file" className="pill pill-blue pill-block">
        {upload.isPending ? "Spracúvam…" : "Vybrať súbor"} <Icon name="arrow" size={16} />
      </label>

      {/* aria-live announces progress and errors to screen-reader users */}
      <p className="status" aria-live="polite">
        {upload.isPending && `Spracúvam dokument: ${STEPS[step].toLowerCase()}…`}
        {upload.isError && <span className="error">Chyba: {upload.error.message}</span>}
      </p>
    </div>
  );
}
