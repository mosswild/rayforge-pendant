import React, { useCallback, useEffect, useRef, useState } from "react";

interface JobPreviewPanelProps {
  token: string;
  open: boolean;
}

const REFRESH_MS = 3000;

export const JobPreviewPanel: React.FC<JobPreviewPanelProps> = ({ token, open }) => {
  const [frameSrc, setFrameSrc] = useState<string | null>(null);
  const [errored, setErrored] = useState(false);
  const [loading, setLoading] = useState(false);
  const prevObjectUrlRef = useRef<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  const fetchPreview = useCallback(async () => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setLoading(true);

    const headers: Record<string, string> = {};
    if (token) headers["X-Pendant-Token"] = token;

    try {
      const res = await fetch(`/api/preview?t=${Date.now()}`, {
        headers,
        cache: "no-store",
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      if (controller.signal.aborted) return;

      const nextUrl = URL.createObjectURL(blob);
      const oldUrl = prevObjectUrlRef.current;
      prevObjectUrlRef.current = nextUrl;
      setFrameSrc(nextUrl);
      setErrored(false);
      if (oldUrl) URL.revokeObjectURL(oldUrl);
    } catch {
      if (!controller.signal.aborted) {
        setErrored(true);
      }
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  }, [token]);

  useEffect(() => {
    if (!open) return;
    void fetchPreview();
    const id = window.setInterval(() => {
      void fetchPreview();
    }, REFRESH_MS);
    return () => {
      window.clearInterval(id);
      controllerRef.current?.abort();
    };
  }, [open, fetchPreview]);

  useEffect(() => {
    return () => {
      if (prevObjectUrlRef.current) {
        URL.revokeObjectURL(prevObjectUrlRef.current);
        prevObjectUrlRef.current = null;
      }
    };
  }, []);

  if (!open) return null;

  return (
    <section className="panel webcam-panel" aria-label="Machine bed job preview">
      <div className="webcam-frame">
        {frameSrc ? (
          <img
            src={frameSrc}
            alt="Job preview on machine bed"
            className="preview-img"
          />
        ) : (
          <div className="webcam-error">
            {errored
              ? "Job preview unavailable — make sure Rayforge canvas is visible"
              : "Loading bed preview..."}
          </div>
        )}
        <div className="webcam-overlay">
          <span className="live-badge preview-badge">
            {errored ? "UNAVAILABLE" : "JOB PREVIEW"}
          </span>
          <button
            type="button"
            className="chip-btn"
            disabled={loading}
            onClick={() => void fetchPreview()}
          >
            {loading ? "..." : "Refresh"}
          </button>
        </div>
      </div>
    </section>
  );
};
