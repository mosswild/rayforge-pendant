import React, { useEffect, useRef, useState } from "react";
import type { MachineState, PendantTile } from "../types";
import { TileIcon } from "../icons";

const HOLD_DURATION_MS = 1200;

interface TileCardProps {
  tile: PendantTile;
  state: MachineState | null;
  editMode: boolean;
  selected: boolean;
  previewState?: "on" | "off" | null;
  disabled: boolean;
  onPress: (tile: PendantTile) => void;
  onSelect: (tileId: string) => void;
  onDelete: (tileId: string) => void;
  onStartDrag: (tile: PendantTile, e: React.PointerEvent) => void;
  onStartResize: (tile: PendantTile, e: React.PointerEvent) => void;
}

function resolveTileDisplay(
  tile: PendantTile,
  state: MachineState | null,
  previewState?: "on" | "off" | null,
) {
  if (tile.kind === "toggle_macro") {
    const isOn =
      previewState != null
        ? previewState === "on"
        : Boolean(state?.toggle_states?.[tile.id]);
    const visual = isOn ? tile.on_state : tile.off_state;
    return {
      icon: visual.icon,
      color: visual.color,
      label: visual.label,
      isActive: isOn,
    };
  }
  if (tile.kind === "builtin") {
    if (tile.action === "toggle_pointer_alignment" && tile.on_state && tile.off_state) {
      const isOn =
        previewState != null
          ? previewState === "on"
          : Boolean(state?.pointer_alignment_enabled);
      const visual = isOn ? tile.on_state : tile.off_state;
      return {
        icon: visual.icon,
        color: visual.color,
        label: visual.label,
        isActive: isOn,
      };
    }
    return {
      icon: tile.icon || "bolt",
      color: tile.color || "#38bdf8",
      label: tile.label || tile.action,
      isActive: false,
    };
  }
  return {
    icon: tile.icon || "bolt",
    color: tile.color || "#38bdf8",
    label: tile.label || "Macro",
    isActive: false,
  };
}

export const TileCard: React.FC<TileCardProps> = ({
  tile,
  state,
  editMode,
  selected,
  previewState,
  disabled,
  onPress,
  onSelect,
  onDelete,
  onStartDrag,
  onStartResize,
}) => {
  const { icon, color, label, isActive } = resolveTileDisplay(
    tile,
    state,
    selected && editMode ? previewState : null,
  );
  const isSendJob = tile.kind === "builtin" && tile.action === "send_job";

  const [holdProgress, setHoldProgress] = useState(0);
  const holdTimerRef = useRef<number | null>(null);
  const holdStartRef = useRef<number>(0);

  const cancelHold = () => {
    if (holdTimerRef.current !== null) {
      window.cancelAnimationFrame(holdTimerRef.current);
      holdTimerRef.current = null;
    }
    setHoldProgress(0);
  };

  useEffect(() => cancelHold, []);

  const handlePointerDown = (e: React.PointerEvent) => {
    if (editMode) {
      onSelect(tile.id);
      onStartDrag(tile, e);
      return;
    }
    if (disabled) return;
    if (isSendJob) {
      e.preventDefault();
      holdStartRef.current = performance.now();
      const tick = (now: number) => {
        const pct = Math.min(1, (now - holdStartRef.current) / HOLD_DURATION_MS);
        setHoldProgress(pct);
        if (pct >= 1) {
          holdTimerRef.current = null;
          setHoldProgress(0);
          onPress(tile);
        } else {
          holdTimerRef.current = window.requestAnimationFrame(tick);
        }
      };
      holdTimerRef.current = window.requestAnimationFrame(tick);
    }
  };

  const handleClick = () => {
    if (editMode || disabled || isSendJob) return;
    onPress(tile);
  };

  const tileStyle: React.CSSProperties = {
    gridColumn: `${tile.col + 1} / span ${tile.w}`,
    gridRow: `${tile.row + 1} / span ${tile.h}`,
    ["--tile-accent" as string]: color,
  };

  return (
    <div
      className={[
        "tile-card",
        isActive ? "tile-active" : "",
        editMode ? "tile-editing" : "",
        selected ? "tile-selected" : "",
        disabled && !editMode ? "tile-disabled" : "",
        isSendJob ? "tile-holdable" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={tileStyle}
      onPointerDown={handlePointerDown}
      onPointerUp={cancelHold}
      onPointerLeave={cancelHold}
      onPointerCancel={cancelHold}
      onClick={handleClick}
      role={editMode ? "group" : "button"}
      tabIndex={disabled && !editMode ? -1 : 0}
      aria-label={isSendJob ? `${label} (press and hold to start)` : label}
      onKeyDown={(e) => {
        if (!editMode && !disabled && !isSendJob && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          onPress(tile);
        }
      }}
    >
      {isSendJob && holdProgress > 0 && (
        <div
          className="hold-fill"
          style={{ transform: `scaleX(${holdProgress})` }}
          aria-hidden="true"
        />
      )}

      {isActive && !editMode && <span className="active-dot" aria-hidden="true" />}

      <div className="tile-content">
        <span className="tile-icon">
          <TileIcon name={icon} size={tile.w >= 2 && tile.h >= 2 ? 32 : 24} />
        </span>
        {tile.show_label && <span className="tile-label">{label}</span>}
        {isSendJob && !editMode && (
          <span className="hold-hint">
            {holdProgress > 0 ? "Holding..." : "Hold 1.2s"}
          </span>
        )}
      </div>

      {editMode && (
        <>
          <button
            type="button"
            className="tile-delete-badge"
            aria-label={`Remove ${label}`}
            onPointerDown={(e) => e.stopPropagation()}
            onClick={(e) => {
              e.stopPropagation();
              onDelete(tile.id);
            }}
          >
            −
          </button>
          <div
            className="tile-resize-grip"
            aria-label={`Resize ${label}`}
            onPointerDown={(e) => {
              e.stopPropagation();
              onSelect(tile.id);
              onStartResize(tile, e);
            }}
          />
        </>
      )}
    </div>
  );
};
