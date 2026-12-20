import React from "react";
import type {
  BuiltinAction,
  MacroInfo,
  PendantTile,
  TileVisualState,
} from "../types";
import { ACCENT_COLORS, ICON_NAMES, TileIcon } from "../icons";

const BUILTIN_OPTIONS: { value: BuiltinAction; label: string; defaultIcon?: string; defaultColor?: string }[] = [
  { value: "toggle_pointer_alignment", label: "Pointer Alignment (Toggle)", defaultIcon: "pointer", defaultColor: "#38bdf8" },
  { value: "toggle_focus_laser", label: "Focus Laser (Toggle)", defaultIcon: "crosshair", defaultColor: "#f59e0b" },
  { value: "frame", label: "Frame", defaultIcon: "frame", defaultColor: "#a855f7" },
  { value: "frame_outline", label: "Frame Outline", defaultIcon: "frame", defaultColor: "#a855f7" },
  { value: "frame_overscan", label: "Frame (with Overscan)", defaultIcon: "frame", defaultColor: "#a855f7" },
  { value: "frame_outline_overscan", label: "Frame Outline (Overscan)", defaultIcon: "frame", defaultColor: "#a855f7" },
  { value: "pointer_dry_run", label: "Pointer Dry Run", defaultIcon: "pointer", defaultColor: "#38bdf8" },
  { value: "home_all", label: "Home All", defaultIcon: "home", defaultColor: "#a855f7" },
  { value: "home_x", label: "Home X", defaultIcon: "home", defaultColor: "#a855f7" },
  { value: "home_y", label: "Home Y", defaultIcon: "home", defaultColor: "#a855f7" },
  { value: "home_z", label: "Home Z", defaultIcon: "home", defaultColor: "#a855f7" },
  { value: "move_to_origin", label: "Move to Origin", defaultIcon: "origin", defaultColor: "#38bdf8" },
  { value: "zero_origin", label: "Zero Work Origin", defaultIcon: "crosshair-zero", defaultColor: "#38bdf8" },
  { value: "clear_alarm", label: "Clear Alarm", defaultIcon: "bolt", defaultColor: "#f59e0b" },
  { value: "reconnect", label: "Reconnect Machine", defaultIcon: "bolt", defaultColor: "#14b8a6" },
  { value: "send_job", label: "Send Job (Confirm Dialog)", defaultIcon: "send", defaultColor: "#22c55e" },
  { value: "send_command", label: "Send Command (G-code)", defaultIcon: "terminal", defaultColor: "#38bdf8" },
  { value: "pause_resume", label: "Pause / Resume", defaultIcon: "pause", defaultColor: "#f59e0b" },
];

interface EditInspectorProps {
  tile: PendantTile | null;
  macros: MacroInfo[];
  stateTab: "on" | "off";
  isNew?: boolean;
  onStateTabChange: (tab: "on" | "off") => void;
  onChange: (updated: PendantTile) => void;
  onClose: () => void;
  onConfirmAdd?: () => void;
}

export const EditInspector: React.FC<EditInspectorProps> = ({
  tile,
  macros,
  stateTab,
  isNew = false,
  onStateTabChange,
  onChange,
  onClose,
  onConfirmAdd,
}) => {

  if (!tile) return null;

  const isStateful =
    tile.kind === "toggle_macro" ||
    (tile.kind === "builtin" &&
      (tile.action === "toggle_pointer_alignment" ||
        tile.action === "toggle_focus_laser") &&
      Boolean(tile.on_state && tile.off_state));

  const statefulTile = isStateful
    ? (tile as { on_state: TileVisualState; off_state: TileVisualState })
    : null;
  const sameLabel = Boolean(
    statefulTile && statefulTile.on_state.label === statefulTile.off_state.label,
  );

  const currentVisual: TileVisualState = statefulTile
    ? stateTab === "on"
      ? statefulTile.on_state
      : statefulTile.off_state
    : {
        icon: (tile as { icon?: string }).icon || "bolt",
        color: (tile as { color?: string }).color || "#38bdf8",
        label: (tile as { label?: string }).label || "",
      };

  const updateVisual = (patch: Partial<TileVisualState>) => {
    if (statefulTile) {
      const key = stateTab === "on" ? "on_state" : "off_state";
      const next: Record<string, unknown> = {
        ...tile,
        [key]: { ...currentVisual, ...patch },
      };
      // Keep ON & OFF labels in sync when they currently match.
      if (patch.label !== undefined && sameLabel) {
        const otherKey = stateTab === "on" ? "off_state" : "on_state";
        next[otherKey] = {
          ...statefulTile[otherKey],
          label: patch.label,
        };
      }
      onChange(next as unknown as PendantTile);
    } else {
      onChange({
        ...tile,
        ...patch,
      } as PendantTile);
    }
  };

  const switchKind = (newKind: PendantTile["kind"]) => {
    if (newKind === tile.kind) return;
    const base = {
      id: tile.id,
      col: tile.col,
      row: tile.row,
      w: tile.w,
      h: tile.h,
      show_label: tile.show_label,
    };
    const firstMacro = macros[0];
    if (newKind === "macro") {
      onChange({
        ...base,
        kind: "macro",
        macro_uid: firstMacro?.uid || "",
        label: firstMacro?.name || "Macro",
        icon: "bolt",
        color: "#38bdf8",
      });
    } else if (newKind === "toggle_macro") {
      onChange({
        ...base,
        kind: "toggle_macro",
        on_macro_uid: macros[0]?.uid || "",
        off_macro_uid: macros[1]?.uid || macros[0]?.uid || "",
        on_state: { icon: "crosshair", color: "#ef4444", label: "On" },
        off_state: { icon: "crosshair-off", color: "#475569", label: "Off" },
      });
    } else {
      onChange({
        ...base,
        kind: "builtin",
        action: "frame",
        label: "Frame",
        icon: "frame",
        color: "#a855f7",
      });
    }
  };

  return (
    <aside className="inspector-sheet" aria-label="Tile inspector">
      <div className="inspector-handle-row">
        <span className="inspector-title">{isNew ? "Add Tile" : "Customize Tile"}</span>
        <div className="status-actions">
          {isNew ? (
            <>
              <button type="button" className="chip-btn" onClick={onClose}>
                Cancel
              </button>
              <button
                type="button"
                className="chip-btn chip-primary"
                onClick={onConfirmAdd}
              >
                Add
              </button>
            </>
          ) : (
            <button type="button" className="chip-btn" onClick={onClose}>
              Close
            </button>
          )}
        </div>
      </div>

      <div className="inspector-body">
        <div className="segmented-control" role="tablist" aria-label="Tile type">
          {(["macro", "toggle_macro", "builtin"] as const).map((k) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={tile.kind === k}
              className={tile.kind === k ? "active" : ""}
              onClick={() => switchKind(k)}
            >
              {k === "macro" ? "Macro" : k === "toggle_macro" ? "ON/OFF Toggle" : "Built-in"}
            </button>
          ))}
        </div>

        {tile.kind === "macro" && (
          <label className="field-row">
            <span>Rayforge Macro</span>
            <select
              value={tile.macro_uid}
              onChange={(e) => onChange({ ...tile, macro_uid: e.target.value })}
            >
              {macros.map((m) => (
                <option key={m.uid} value={m.uid}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
        )}

        {tile.kind === "toggle_macro" && (
          <>
            <label className="field-row">
              <span>ON Macro</span>
              <select
                value={tile.on_macro_uid}
                onChange={(e) => onChange({ ...tile, on_macro_uid: e.target.value })}
              >
                {macros.map((m) => (
                  <option key={m.uid} value={m.uid}>
                    {m.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field-row">
              <span>OFF Macro</span>
              <select
                value={tile.off_macro_uid}
                onChange={(e) => onChange({ ...tile, off_macro_uid: e.target.value })}
              >
                {macros.map((m) => (
                  <option key={m.uid} value={m.uid}>
                    {m.name}
                  </option>
                ))}
              </select>
            </label>
          </>
        )}

        {tile.kind === "builtin" && (
          <label className="field-row">
            <span>Built-in Action</span>
            <select
              value={tile.action}
              onChange={(e) => {
                const action = e.target.value as BuiltinAction;
                const meta = BUILTIN_OPTIONS.find((o) => o.value === action);
                if (
                  action === "toggle_pointer_alignment" ||
                  action === "toggle_focus_laser"
                ) {
                  const isFocus = action === "toggle_focus_laser";
                  onChange({
                    ...tile,
                    action,
                    on_state: {
                      icon: isFocus ? "crosshair" : "pointer",
                      color: isFocus ? "#f59e0b" : "#38bdf8",
                      label: isFocus ? "Focus On" : "Pointer",
                    },
                    off_state: {
                      icon: isFocus ? "crosshair-off" : "pointer",
                      color: "#475569",
                      label: isFocus ? "Focus Off" : "Pointer",
                    },
                  });
                } else {
                  const shortName =
                    action === "send_command"
                      ? "Send Command"
                      : action === "send_job"
                        ? "Send Job"
                        : meta?.label || action;
                  onChange({
                    ...tile,
                    action,
                    on_state: undefined,
                    off_state: undefined,
                    icon: meta?.defaultIcon || tile.icon,
                    color: meta?.defaultColor || tile.color,
                    label: shortName,
                  });
                }
              }}
            >
              {BUILTIN_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>
        )}

        {isStateful && (
          <div className="segmented-control" role="tablist" aria-label="Visual state">
            <button
              type="button"
              role="tab"
              aria-selected={stateTab === "on"}
              className={stateTab === "on" ? "active" : ""}
              onClick={() => onStateTabChange("on")}
            >
              ON State
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={stateTab === "off"}
              className={stateTab === "off" ? "active" : ""}
              onClick={() => onStateTabChange("off")}
            >
              OFF State
            </button>
          </div>
        )}

        <label className="field-row">
          <span>
            {isStateful
              ? sameLabel
                ? "Label (shared by ON & OFF)"
                : stateTab === "on"
                  ? "ON State Label"
                  : "OFF State Label"
              : "Label"}
          </span>
          <input
            type="text"
            value={currentVisual.label}
            onChange={(e) => updateVisual({ label: e.target.value })}
            placeholder="Tile label"
          />
        </label>

        {statefulTile && (
          <label className="toggle-row">
            <span>Use same label for ON &amp; OFF</span>
            <input
              type="checkbox"
              checked={sameLabel}
              onChange={(e) => {
                if (e.target.checked) {
                  onChange({
                    ...tile,
                    on_state: { ...statefulTile.on_state, label: currentVisual.label },
                    off_state: { ...statefulTile.off_state, label: currentVisual.label },
                  } as PendantTile);
                } else {
                  const base = currentVisual.label.trim() || "Toggle";
                  onChange({
                    ...tile,
                    on_state: { ...statefulTile.on_state, label: `${base} On` },
                    off_state: { ...statefulTile.off_state, label: `${base} Off` },
                  } as PendantTile);
                }
              }}
            />
          </label>
        )}

        <div className="icon-picker" role="group" aria-label="Select icon">
          {ICON_NAMES.map((iconName) => (
            <button
              key={iconName}
              type="button"
              className={`icon-choice ${currentVisual.icon === iconName ? "selected" : ""}`}
              onClick={() => updateVisual({ icon: iconName })}
              aria-label={iconName}
            >
              <TileIcon name={iconName} size={20} />
            </button>
          ))}
        </div>

        <div className="color-picker" role="group" aria-label="Select accent color">
          {ACCENT_COLORS.map((hex) => (
            <button
              key={hex}
              type="button"
              className={`color-swatch ${currentVisual.color === hex ? "selected" : ""}`}
              style={{ backgroundColor: hex }}
              onClick={() => updateVisual({ color: hex })}
              aria-label={`Color ${hex}`}
            />
          ))}
        </div>

        <label className="toggle-row">
          <span>Show Label</span>
          <input
            type="checkbox"
            checked={tile.show_label}
            onChange={(e) => onChange({ ...tile, show_label: e.target.checked })}
          />
        </label>
      </div>
    </aside>
  );
};
