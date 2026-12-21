import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  UnauthorizedError,
  connectPendantWs,
  fetchState,
  readStoredToken,
  saveLayout,
  saveToken,
  sendAction,
} from "./api";
import type { MachineState, PendantLayout, PendantTile } from "./types";
import { StatusBar, type PreviewMode } from "./components/StatusBar";
import { WebcamPanel } from "./components/WebcamPanel";
import { JobPreviewPanel } from "./components/JobPreviewPanel";
import { JobProgressBar } from "./components/JobProgressBar";
import { JogPanel } from "./components/JogPanel";
import { TileGrid } from "./components/TileGrid";
import { EditInspector } from "./components/EditInspector";
import { StopBar } from "./components/StopBar";
import { PinGate } from "./components/PinGate";
import { SendJobDialog } from "./components/SendJobDialog";
import { SendCommandDialog } from "./components/SendCommandDialog";

export const App: React.FC = () => {
  const [token, setToken] = useState<string>(() => readStoredToken());
  const [needsPin, setNeedsPin] = useState(false);
  const [pinError, setPinError] = useState("");
  const [wsConnected, setWsConnected] = useState(false);
  const [state, setState] = useState<MachineState | null>(null);
  const [layout, setLayout] = useState<PendantLayout>({
    columns: 4,
    jog_collapsed: false,
    tiles: [],
  });
  const [webcamEnabled, setWebcamEnabled] = useState(false);
  const [previewMode, setPreviewMode] = useState<PreviewMode>("none");
  const [editMode, setEditMode] = useState(false);
  const [selectedTileId, setSelectedTileId] = useState<string | null>(null);
  const [draftNewTile, setDraftNewTile] = useState<PendantTile | null>(null);
  const [inspectorStateTab, setInspectorStateTab] = useState<"on" | "off">("on");
  const [confirmSendOpen, setConfirmSendOpen] = useState(false);
  const [commandDialogOpen, setCommandDialogOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const saveTimerRef = useRef<number | null>(null);
  const saveSeqRef = useRef<number>(0);
  const saveInFlightRef = useRef<boolean>(false);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((prev) => (prev === msg ? null : prev));
    }, 2400);
  }, []);

  useEffect(() => {
    let active = true;
    fetchState(token)
      .then((data) => {
        if (!active) return;
        setState(data.state);
        setLayout(data.layout);
        setWebcamEnabled(data.webcam_enabled);
        setNeedsPin(false);
        setPinError("");
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof UnauthorizedError) {
          setNeedsPin(true);
        }
      });

    const disconnect = connectPendantWs(
      token,
      (msg) => {
        if (!active) return;
        if (msg.type === "state_update") {
          setState(msg.state as MachineState);
          if (msg.layout && !saveInFlightRef.current) {
            setLayout(msg.layout as PendantLayout);
          }
          if (typeof msg.webcam_enabled === "boolean") {
            setWebcamEnabled(msg.webcam_enabled);
          }
          setNeedsPin(false);
        } else if (msg.type === "layout_update" && msg.layout) {
          if (!saveInFlightRef.current) {
            setLayout(msg.layout as PendantLayout);
          }
        } else if (msg.type === "error" && typeof msg.error === "string") {
          showToast(msg.error);
        }
      },
      (connected) => {
        if (active) setWsConnected(connected);
      },
      () => {
        if (active) setNeedsPin(true);
      },
    );

    return () => {
      active = false;
      disconnect();
    };
  }, [token, showToast]);

  const persistLayout = useCallback(
    (next: PendantLayout, immediate = false) => {
      setLayout(next);
      const seq = ++saveSeqRef.current;
      saveInFlightRef.current = true;

      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
        saveTimerRef.current = null;
      }

      const flush = async () => {
        try {
          const saved = await saveLayout(next, token);
          if (seq === saveSeqRef.current) {
            setLayout(saved);
          }
        } catch (err) {
          if (err instanceof UnauthorizedError) {
            setNeedsPin(true);
          } else {
            showToast("Could not save layout");
          }
        } finally {
          if (seq === saveSeqRef.current) {
            saveInFlightRef.current = false;
          }
        }
      };

      if (immediate) {
        void flush();
      } else {
        saveTimerRef.current = window.setTimeout(() => {
          saveTimerRef.current = null;
          void flush();
        }, 200);
      }
    },
    [token, showToast],
  );

  const handleAction = useCallback(
    async (payload: Record<string, unknown>, label?: string) => {
      try {
        await sendAction(payload, token);
        if (label) showToast(label);
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          setNeedsPin(true);
        } else {
          showToast(err instanceof Error ? err.message : "Action failed");
        }
      }
    },
    [token, showToast],
  );

  const handleTilePress = useCallback(
    (tile: PendantTile) => {
      if (tile.kind === "macro") {
        void handleAction({ type: "macro", macro_uid: tile.macro_uid }, tile.label);
      } else if (tile.kind === "toggle_macro") {
        void handleAction({
          type: "toggle_macro",
          tile_id: tile.id,
          on_macro_uid: tile.on_macro_uid,
          off_macro_uid: tile.off_macro_uid,
        });
      } else if (tile.kind === "builtin") {
        if (tile.action === "send_job") {
          setConfirmSendOpen(true);
          return;
        }
        if (tile.action === "send_command") {
          setCommandDialogOpen(true);
          return;
        }
        void handleAction({ type: "builtin", action: tile.action }, tile.label);
      }
    },
    [handleAction],
  );

  const handleAddTile = (targetCol?: number, targetRow?: number) => {
    const fallbackRow = layout.tiles.reduce((m, t) => Math.max(m, t.row + t.h), 0);
    const col = targetCol !== undefined ? targetCol : 0;
    const row = targetRow !== undefined ? targetRow : fallbackRow;
    const firstMacro = state?.macros?.[0];
    const newTile: PendantTile = {
      id: `tile_${Date.now()}`,
      kind: firstMacro ? "macro" : "builtin",
      ...(firstMacro
        ? {
            macro_uid: firstMacro.uid,
            label: firstMacro.name,
            icon: "bolt",
            color: "#38bdf8",
          }
        : {
            action: "frame" as const,
            label: "Frame",
            icon: "frame",
            color: "#a855f7",
          }),
      col,
      row,
      w: 1,
      h: 1,
      show_label: true,
    } as PendantTile;

    setDraftNewTile(newTile);
    setSelectedTileId(newTile.id);
  };

  const handleConfirmAddTile = () => {
    if (!draftNewTile) return;
    const next = { ...layout, tiles: [...layout.tiles, draftNewTile] };
    setDraftNewTile(null);
    setSelectedTileId(null);
    persistLayout(next, true);
  };

  const handleCancelDraftTile = () => {
    setDraftNewTile(null);
    setSelectedTileId(null);
  };

  const handleDeleteTile = (id: string) => {
    if (draftNewTile && draftNewTile.id === id) {
      handleCancelDraftTile();
      return;
    }
    const next = {
      ...layout,
      tiles: layout.tiles.filter((t) => t.id !== id),
    };
    if (selectedTileId === id) setSelectedTileId(null);
    void persistLayout(next);
  };

  const handleUpdateTile = (updated: PendantTile) => {
    if (draftNewTile && draftNewTile.id === updated.id) {
      setDraftNewTile(updated);
      return;
    }
    const next = {
      ...layout,
      tiles: layout.tiles.map((t) => (t.id === updated.id ? updated : t)),
    };
    void persistLayout(next);
  };

  const handlePinSubmit = async (pin: string) => {
    try {
      const data = await fetchState(pin);
      saveToken(pin);
      setToken(pin);
      setState(data.state);
      setLayout(data.layout);
      setWebcamEnabled(data.webcam_enabled);
      setNeedsPin(false);
      setPinError("");
    } catch {
      setPinError("Incorrect PIN — try again.");
    }
  };

  const isEditingNew = Boolean(
    editMode && draftNewTile && selectedTileId === draftNewTile.id,
  );
  const selectedTile = isEditingNew
    ? draftNewTile
    : editMode && selectedTileId
      ? layout.tiles.find((t) => t.id === selectedTileId) || null
      : null;

  const displayLayout: PendantLayout =
    editMode && draftNewTile
      ? { ...layout, tiles: [...layout.tiles, draftNewTile] }
      : layout;

  return (
    <div className="pendant-shell">
      <StatusBar
        state={state}
        wsConnected={wsConnected}
        webcamEnabled={webcamEnabled}
        previewMode={previewMode}
        onTogglePreview={(target) =>
          setPreviewMode((cur) => (cur === target ? "none" : target))
        }
        editMode={editMode}
        onToggleEdit={() => {
          setEditMode((m) => !m);
          setSelectedTileId(null);
          setDraftNewTile(null);
        }}
        onAddTile={handleAddTile}
      />

      <main className="pendant-main">
        {!editMode && state && (
          <JobProgressBar status={state.status} progress={state.job_progress} />
        )}
        {!editMode && (
          <WebcamPanel
            token={token}
            open={webcamEnabled && previewMode === "webcam"}
          />
        )}
        {!editMode && (
          <JobPreviewPanel token={token} open={previewMode === "job"} />
        )}

        {!editMode && (
          <JogPanel
            collapsed={layout.jog_collapsed}
            disabled={!wsConnected || !state?.can_run_macros}
            position={state?.position || { x: 0, y: 0, z: 0 }}
            onToggleCollapse={() =>
              void persistLayout({ ...layout, jog_collapsed: !layout.jog_collapsed })
            }
            onJog={(axis, distance) =>
              void handleAction({ type: "jog", axis, distance })
            }
          />
        )}

        <TileGrid
          layout={displayLayout}
          state={state}
          editMode={editMode}
          selectedTileId={selectedTileId}
          inspectorStateTab={inspectorStateTab}
          onSelectTile={(id) => {
            if (draftNewTile && id !== draftNewTile.id) {
              setDraftNewTile(null);
            }
            setSelectedTileId(id);
          }}
          onTilePress={handleTilePress}
          onUpdateTiles={(tiles) => {
            if (draftNewTile) {
              const movedDraft = tiles.find((t) => t.id === draftNewTile.id);
              if (movedDraft) setDraftNewTile(movedDraft);
              const existing = tiles.filter((t) => t.id !== draftNewTile.id);
              persistLayout({ ...layout, tiles: existing }, true);
            } else {
              persistLayout({ ...layout, tiles }, true);
            }
          }}
          onDeleteTile={handleDeleteTile}
          onAddTileAt={(col, row) => handleAddTile(col, row)}
        />
      </main>

      {toast && (
        <div className="toast-pill" role="status" aria-live="polite">
          {toast}
        </div>
      )}

      {editMode && selectedTile ? (
        <EditInspector
          tile={selectedTile}
          macros={state?.macros || []}
          stateTab={inspectorStateTab}
          isNew={isEditingNew}
          onStateTabChange={setInspectorStateTab}
          onChange={handleUpdateTile}
          onClose={isEditingNew ? handleCancelDraftTile : () => setSelectedTileId(null)}
          onConfirmAdd={handleConfirmAddTile}
        />
      ) : (
        <StopBar
          disabled={!wsConnected}
          active={state?.status === "RUN" || state?.status === "HOLD"}
          onStop={() => void handleAction({ type: "stop" }, "Stop Job sent")}
        />
      )}

      <PinGate open={needsPin} error={pinError} onSubmit={handlePinSubmit} />

      <SendJobDialog
        open={confirmSendOpen}
        machineName={state?.machine_name || "machine"}
        onCancel={() => setConfirmSendOpen(false)}
        onConfirm={() => {
          setConfirmSendOpen(false);
          void handleAction({ type: "builtin", action: "send_job" }, "Job started");
        }}
      />

      <SendCommandDialog
        open={commandDialogOpen}
        onCancel={() => setCommandDialogOpen(false)}
        onSend={(command) => {
          setCommandDialogOpen(false);
          void handleAction({ type: "gcode", command }, "G-code sent");
        }}
      />
    </div>
  );
};

export default App;
