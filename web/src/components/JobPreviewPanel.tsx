import React, { useCallback, useEffect, useRef, useState } from "react";

interface JobPreviewPanelProps {
  token: string;
  open: boolean;
}

const REFRESH_MS = 3000;
const MIN_SCALE = 1;
const MAX_SCALE = 6;

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

export const JobPreviewPanel: React.FC<JobPreviewPanelProps> = ({ token, open }) => {
  const [frameSrc, setFrameSrc] = useState<string | null>(null);
  const [errored, setErrored] = useState(false);
  const [loading, setLoading] = useState(false);
  const [scale, setScale] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });

  const prevObjectUrlRef = useRef<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const pointersRef = useRef<Map<number, { x: number; y: number }>>(new Map());
  const pinchStartRef = useRef<{ dist: number; scale: number } | null>(null);
  const lastTapRef = useRef<number>(0);

  const clampOffset = useCallback((x: number, y: number, s: number) => {
    const el = stageRef.current;
    if (!el || s <= 1) return { x: 0, y: 0 };
    const maxX = ((s - 1) * el.clientWidth) / 2;
    const maxY = ((s - 1) * el.clientHeight) / 2;
    return { x: clamp(x, -maxX, maxX), y: clamp(y, -maxY, maxY) };
  }, []);

  const applyScale = useCallback(
    (nextScale: number) => {
      const clamped = clamp(Number(nextScale.toFixed(2)), MIN_SCALE, MAX_SCALE);
      setScale(clamped);
      setOffset((prev) => clampOffset(prev.x, prev.y, clamped));
    },
    [clampOffset],
  );

  const resetZoom = useCallback(() => {
    setScale(1);
    setOffset({ x: 0, y: 0 });
  }, []);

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
    if (!open) {
      resetZoom();
      return;
    }
    void fetchPreview();
    const id = window.setInterval(() => {
      void fetchPreview();
    }, REFRESH_MS);
    return () => {
      window.clearInterval(id);
      controllerRef.current?.abort();
    };
  }, [open, fetchPreview, resetZoom]);

  // Non-passive wheel listener so scroll-to-zoom doesn't scroll the page.
  useEffect(() => {
    const el = stageRef.current;
    if (!el || !open) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.18 : 1 / 1.18;
      setScale((prev) => {
        const next = clamp(Number((prev * factor).toFixed(2)), MIN_SCALE, MAX_SCALE);
        setOffset((o) => clampOffset(o.x, o.y, next));
        return next;
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [open, clampOffset]);

  useEffect(() => {
    return () => {
      if (prevObjectUrlRef.current) {
        URL.revokeObjectURL(prevObjectUrlRef.current);
        prevObjectUrlRef.current = null;
      }
    };
  }, []);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest("button")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    pointersRef.current.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (pointersRef.current.size === 2) {
      const [p1, p2] = Array.from(pointersRef.current.values());
      const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
      pinchStartRef.current = { dist: Math.max(dist, 1), scale };
    } else if (pointersRef.current.size === 1) {
      const now = Date.now();
      if (now - lastTapRef.current < 280) {
        lastTapRef.current = 0;
        if (scale > 1.05) {
          resetZoom();
        } else {
          applyScale(2.5);
        }
      } else {
        lastTapRef.current = now;
      }
    }
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const prev = pointersRef.current.get(e.pointerId);
    if (!prev) return;
    const next = { x: e.clientX, y: e.clientY };

    if (pointersRef.current.size === 2 && pinchStartRef.current) {
      pointersRef.current.set(e.pointerId, next);
      const [p1, p2] = Array.from(pointersRef.current.values());
      const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
      const nextScale = clamp(
        (pinchStartRef.current.scale * dist) / pinchStartRef.current.dist,
        MIN_SCALE,
        MAX_SCALE,
      );
      setScale(nextScale);
      setOffset((o) => clampOffset(o.x, o.y, nextScale));
      return;
    }

    if (pointersRef.current.size === 1 && scale > 1) {
      const dx = next.x - prev.x;
      const dy = next.y - prev.y;
      pointersRef.current.set(e.pointerId, next);
      setOffset((o) => clampOffset(o.x + dx, o.y + dy, scale));
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    pointersRef.current.delete(e.pointerId);
    if (pointersRef.current.size < 2) {
      pinchStartRef.current = null;
    }
  };

  if (!open) return null;

  return (
    <section className="panel webcam-panel" aria-label="Machine bed job preview">
      <div
        ref={stageRef}
        className={`webcam-frame preview-stage ${scale > 1 ? "is-zoomed" : ""}`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        {frameSrc ? (
          <img
            src={frameSrc}
            alt="Job preview on machine bed"
            className="preview-img"
            draggable={false}
            style={{
              transform: `translate(${offset.x}px, ${offset.y}px) scale(${scale})`,
            }}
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

        {frameSrc && (
          <div className="zoom-controls" role="group" aria-label="Preview zoom controls">
            <button
              type="button"
              className="zoom-btn"
              disabled={scale <= MIN_SCALE}
              onClick={() => applyScale(scale / 1.4)}
              aria-label="Zoom out"
            >
              −
            </button>
            <button
              type="button"
              className="zoom-btn zoom-readout"
              disabled={scale <= MIN_SCALE}
              onClick={resetZoom}
              aria-label="Reset zoom"
              title="Reset zoom"
            >
              {Math.round(scale * 100)}%
            </button>
            <button
              type="button"
              className="zoom-btn"
              disabled={scale >= MAX_SCALE}
              onClick={() => applyScale(scale * 1.4)}
              aria-label="Zoom in"
            >
              +
            </button>
          </div>
        )}
      </div>
    </section>
  );
};
