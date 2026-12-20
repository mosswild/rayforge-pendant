import React from "react";
import type { MachineState } from "../types";
import { TileIcon } from "../icons";

interface StatusBarProps {
  state: MachineState | null;
  wsConnected: boolean;
  webcamEnabled: boolean;
  webcamOpen: boolean;
  onToggleWebcam: () => void;
  editMode: boolean;
  onToggleEdit: () => void;
  onAddTile: () => void;
}

export const StatusBar: React.FC<StatusBarProps> = ({
  state,
  wsConnected,
  webcamEnabled,
  webcamOpen,
  onToggleWebcam,
  editMode,
  onToggleEdit,
  onAddTile,
}) => {
  const status = !wsConnected ? "OFFLINE" : state?.status || "UNKNOWN";
  const statusClass = status.toLowerCase();

  return (
    <header className="status-bar">
      <div className="status-pill">
        <span className={`status-dot status-${statusClass}`} aria-hidden="true" />
        <span className="machine-name">{state?.machine_name || "Rayforge"}</span>
        <span className="status-sep">•</span>
        <span className={`status-text status-${statusClass}`}>{status}</span>
      </div>

      <div className="status-actions">
        {editMode ? (
          <>
            <button type="button" className="chip-btn" onClick={onAddTile}>
              + Add
            </button>
            <button
              type="button"
              className="chip-btn chip-primary"
              onClick={onToggleEdit}
            >
              Done
            </button>
          </>
        ) : (
          <>
            {webcamEnabled && (
              <button
                type="button"
                className={`chip-btn icon-only ${webcamOpen ? "chip-active" : ""}`}
                onClick={onToggleWebcam}
                aria-label={webcamOpen ? "Hide webcam" : "Show webcam"}
                aria-pressed={webcamOpen}
              >
                <TileIcon name="camera" size={16} />
              </button>
            )}
            <button type="button" className="chip-btn" onClick={onToggleEdit}>
              Edit
            </button>
          </>
        )}
      </div>
    </header>
  );
};
