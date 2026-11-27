import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api } from "../api";

export function UploadPanel({ onProcessed }: { onProcessed: (id: string) => void }) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const upload = useMutation({
    mutationFn: api.uploadClaim,
    onSuccess: (claim) => {
      queryClient.setQueryData(["claim", claim.id], claim);
      queryClient.invalidateQueries({ queryKey: ["claims"] });
      queryClient.invalidateQueries({ queryKey: ["metrics"] });
      onProcessed(claim.id);
    },
  });

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0];
    if (file) upload.mutate(file);
  };

  return (
    <div className="card">
      <h2>Nové hlásenie</h2>
      <div
        className={`dropzone${dragging ? " dragging" : ""}`}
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
        <label htmlFor="claim-file">Pretiahnite PDF sem alebo vyberte súbor</label>
        <input
          id="claim-file"
          ref={inputRef}
          type="file"
          accept="application/pdf"
          disabled={upload.isPending}
          onChange={(e) => {
            handleFiles(e.target.files);
            if (inputRef.current) inputRef.current.value = "";
          }}
        />
      </div>
      {/* aria-live announces progress and errors to screen-reader users */}
      <p className="status" aria-live="polite">
        {upload.isPending && "Spracúvam dokument… (extrakcia, klasifikácia, zhrnutie)"}
        {upload.isError && <span className="error">Chyba: {upload.error.message}</span>}
      </p>
    </div>
  );
}
