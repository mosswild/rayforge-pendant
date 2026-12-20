import type { PendantLayout, ServerPayload } from "./types";

const TOKEN_STORAGE_KEY = "rayforge_pendant_token";

export function readStoredToken(): string {
  const params = new URLSearchParams(window.location.search);
  const urlToken = params.get("token");
  if (urlToken) {
    localStorage.setItem(TOKEN_STORAGE_KEY, urlToken);
    // Clean token out of the address bar after saving locally.
    params.delete("token");
    const qs = params.toString();
    const cleanUrl = window.location.pathname + (qs ? `?${qs}` : "");
    window.history.replaceState({}, "", cleanUrl);
    return urlToken;
  }
  return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function saveToken(token: string): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function authHeaders(token: string): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["X-Pendant-Token"] = token;
  }
  return headers;
}

export class UnauthorizedError extends Error {
  constructor() {
    super("Unauthorized");
    this.name = "UnauthorizedError";
  }
}

export async function fetchState(token: string): Promise<ServerPayload> {
  const res = await fetch("/api/state", { headers: authHeaders(token) });
  if (res.status === 401) throw new UnauthorizedError();
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as ServerPayload;
}

export async function saveLayout(
  layout: PendantLayout,
  token: string,
): Promise<PendantLayout> {
  const res = await fetch("/api/layout", {
    method: "PUT",
    headers: authHeaders(token),
    body: JSON.stringify(layout),
  });
  if (res.status === 401) throw new UnauthorizedError();
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = (await res.json()) as { layout: PendantLayout };
  return data.layout;
}

export async function sendAction(
  payload: Record<string, unknown>,
  token: string,
): Promise<void> {
  const res = await fetch("/api/action", {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(payload),
  });
  if (res.status === 401) throw new UnauthorizedError();
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
}

export function webcamUrl(token: string, cacheBust: number): string {
  const params = new URLSearchParams();
  params.set("t", String(cacheBust));
  if (token) params.set("token", token);
  return `/api/webcam?${params.toString()}`;
}

export function connectPendantWs(
  token: string,
  onMessage: (msg: Record<string, unknown>) => void,
  onStatus: (connected: boolean) => void,
  onUnauthorized: () => void,
): () => void {
  let closed = false;
  let ws: WebSocket | null = null;
  let retryTimer: number | null = null;

  const open = () => {
    if (closed) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const qs = token ? `?token=${encodeURIComponent(token)}` : "";
    ws = new WebSocket(`${proto}//${window.location.host}/ws${qs}`);

    ws.onopen = () => onStatus(true);
    ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(String(ev.data)) as Record<string, unknown>;
        onMessage(parsed);
      } catch {
        // Ignore malformed frames
      }
    };
    ws.onclose = async () => {
      onStatus(false);
      if (closed) return;
      // Check if disconnect was due to missing/invalid PIN
      try {
        await fetchState(token);
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          onUnauthorized();
          return;
        }
      }
      retryTimer = window.setTimeout(open, 1500);
    };
    ws.onerror = () => {
      ws?.close();
    };
  };

  open();

  return () => {
    closed = true;
    if (retryTimer !== null) window.clearTimeout(retryTimer);
    ws?.close();
  };
}
