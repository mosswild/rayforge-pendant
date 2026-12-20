import React from "react";
import type {
  BuiltinAction,
  MacroInfo,
  PendantTile,
  TileVisualState,
} from "../types";
import { ACCENT_COLORS, ICON_NAMES, TileIcon } from "../icons";

const BUILTIN_OPTIONS: { value: BuiltinAction; label: string }[] = [
  { value: "toggle_pointer_alignment", label: "Pointer Alignment (Toggle)" },
  { value: "frame", label: "Frame" },
  { value: "frame_outline", label: "Frame Outline" },
  { value: "frame_overscan", label: "Frame (with Overscan)" },
  { value: "frame_outline_overscan", label: "Frame Outline (Overscan)" },
  { value: "home_all", label: "Home All" },
  { value: "home_x", label: "Home X" },
  { value: "home_y", label: "Home Y" },
  { value: "home_z", label: "Home Z" },
  { value: "send_job", label: "Send Job (Confirm Dialog)" },
  { value: "send_command", label: "Send Command (G-code)" },
  { value: "pause_resume", label: "Pause / Resume" },
];

interface EditInspectorProps {
  tile: PendantTile | null;
  macros: MacroInfo[];
  stateTab: "on" | "off";
  onStateTabChange: (tab: "on" | "off") => void;
  onChange: (updated: PendantTile) => void;
  onClose: () => void;
}

export const EditInspector: React.FC<EditInspectorProps> = ({
  tile,
  macros,
  stateTab,
  onStateTabChange,
  onChange,
  onClose,
}) => {

  if (!tile) return null;

  const isStateful =
    tile.kind === "toggle_macro" ||
    (tile.kind === "builtin" &&
      tile.action === "toggle_pointer_alignment" &&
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
        <span className="inspector-title">Customize Tile</span>
        <button type="button" className="chip-btn" onClick={onClose}>
          Close
        </button>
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
                if (action === "toggle_pointer_alignment") {
                  onChange({
                    ...tile,
                    action,
                    on_state: tile.on_state || {
                      icon: "pointer",
                      color: "#38bdf8",
                      label: "Pointer",
                    },
                    off_state: tile.off_state || {
                      icon: "pointer",
                      color: "#475569",
                      label: "Pointer",
                    },
                  });
                } else {
                  const defaultLabel =
                    action === "send_command"
                      ? "Send Command"
                      : BUILTIN_OPTIONS.find((o) => o.value === action)?.label || action;
                  onChange({
                    ...tile,
                    action,
                    on_state: undefined,
                    off_state: undefined,
                    icon: action === "send_command" ? "terminal" : tile.icon,
                    label: defaultLabel,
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
