import React, { useEffect, useRef, useState } from "react";

interface WebcamPanelProps {
  token: string;
  open: boolean;
}

const FRAME_DELAY_MS = 500;
const RETRY_DELAY_MS = 2000;

export const WebcamPanel: React.FC<WebcamPanelProps> = ({ token, open }) => {
  const [frameSrc, setFrameSrc] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [errored, setErrored] = useState(false);
  const prevObjectUrlRef = useRef<string | null>(null);

  useEffect(() => {
    if (!open || paused) return;

    let cancelled = false;
    let timerId: number | null = null;
    let controller: AbortController | null = null;

    const fetchNext = async () => {
      if (cancelled) return;
      controller = new AbortController();
      const headers: Record<string, string> = {};
      if (token) headers["X-Pendant-Token"] = token;

      try {
        const res = await fetch(`/api/webcam?snapshot=1&t=${Date.now()}`, {
          headers,
          cache: "no-store",
          signal: controller.signal,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const blob = await res.blob();
        if (cancelled) return;

        const nextUrl = URL.createObjectURL(blob);
        const oldUrl = prevObjectUrlRef.current;
        prevObjectUrlRef.current = nextUrl;
        setFrameSrc(nextUrl);
        setErrored(false);
        if (oldUrl) URL.revokeObjectURL(oldUrl);

        timerId = window.setTimeout(fetchNext, FRAME_DELAY_MS);
      } catch {
        if (cancelled) return;
        setErrored(true);
        timerId = window.setTimeout(fetchNext, RETRY_DELAY_MS);
      }
    };

    void fetchNext();

    return () => {
      cancelled = true;
      if (timerId !== null) window.clearTimeout(timerId);
      controller?.abort();
    };
  }, [open, paused, token]);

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
    <section className="panel webcam-panel" aria-label="Enclosure webcam preview">
      <div className="webcam-frame">
        {frameSrc ? (
          <img
            src={frameSrc}
            alt="Laser enclosure live view"
            className="webcam-img"
          />
        ) : (
          <div className="webcam-error">
            {errored
              ? "Webcam unreachable — check URL in Rayforge Preferences"
              : "Connecting to webcam..."}
          </div>
        )}
        <div className="webcam-overlay">
          <span className="live-badge">
            {paused ? "PAUSED" : errored ? "RECONNECTING" : "LIVE"}
          </span>
          <button
            type="button"
            className="chip-btn"
            onClick={() => {
              setErrored(false);
              setPaused((p) => !p);
            }}
          >
            {paused ? "Resume" : "Pause"}
          </button>
        </div>
      </div>
    </section>
  );
};
