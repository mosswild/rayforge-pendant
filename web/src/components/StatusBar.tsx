import React from "react";
import type { MachineState } from "../types";
import { TileIcon } from "../icons";

export type PreviewMode = "none" | "webcam" | "job";

interface StatusBarProps {
  state: MachineState | null;
  wsConnected: boolean;
  webcamEnabled: boolean;
  previewMode: PreviewMode;
  onTogglePreview: (target: "webcam" | "job") => void;
  editMode: boolean;
  onToggleEdit: () => void;
  onAddTile: () => void;
}

export const StatusBar: React.FC<StatusBarProps> = ({
  state,
  wsConnected,
  webcamEnabled,
  previewMode,
  onTogglePreview,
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
            <button
              type="button"
              className={`chip-btn icon-only ${previewMode === "job" ? "chip-active" : ""}`}
              onClick={() => onTogglePreview("job")}
              aria-label={previewMode === "job" ? "Hide job preview" : "Show job preview"}
              aria-pressed={previewMode === "job"}
              title="Job preview on machine bed"
            >
              <TileIcon name="bed-preview" size={16} />
            </button>
            {webcamEnabled && (
              <button
                type="button"
                className={`chip-btn icon-only ${previewMode === "webcam" ? "chip-active" : ""}`}
                onClick={() => onTogglePreview("webcam")}
                aria-label={previewMode === "webcam" ? "Hide webcam" : "Show webcam"}
                aria-pressed={previewMode === "webcam"}
                title="Enclosure webcam"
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
