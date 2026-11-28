import { useEffect, useRef, useState } from "react";
import { fetchPdf } from "../api";
import { Icon } from "./Icon";

// Modal with a PDF (original claim document or the insurance policy) shown in the browser viewer.
// Native <dialog>: focus trap, Escape to close and the backdrop come from the browser.
export function DocumentDialog({ title, path, onClose }: { title: string; path: string; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal?.();
    return () => dialog?.close?.();
  }, []);

  useEffect(() => {
    let objectUrl: string | null = null;
    let active = true;
    fetchPdf(path)
      .then((u) => {
        objectUrl = u;
        if (active) setUrl(u);
      })
      .catch((e: Error) => active && setError(e.message));
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path]);

  return (
    <dialog ref={ref} className="doc-dialog" aria-labelledby="doc-dialog-title" onClose={onClose}>
      <header className="doc-dialog-head">
        <h2 id="doc-dialog-title">{title}</h2>
        <button className="doc-dialog-close" onClick={onClose} aria-label="Zavrieť">
          ✕
        </button>
      </header>
      <div className="doc-dialog-body">
        {error ? (
          <p className="doc-dialog-msg error">
            <Icon name="file" size={22} /> {error}
          </p>
        ) : url ? (
          <iframe src={url} title={title} />
        ) : (
          <p className="doc-dialog-msg muted">Načítavam dokument…</p>
        )}
      </div>
    </dialog>
  );
}
