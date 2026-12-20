import React, { useRef, useState } from "react";
import type { MachineState, PendantLayout, PendantTile } from "../types";
import { TileCard } from "./TileCard";

const COLS = 4;
const ROW_HEIGHT = 82;
const GAP = 10;

interface TileGridProps {
  layout: PendantLayout;
  state: MachineState | null;
  editMode: boolean;
  selectedTileId: string | null;
  inspectorStateTab: "on" | "off";
  onSelectTile: (id: string | null) => void;
  onTilePress: (tile: PendantTile) => void;
  onUpdateTiles: (tiles: PendantTile[]) => void;
  onDeleteTile: (id: string) => void;
  onAddTileAt: (col: number, row: number) => void;
}

function tilesOverlap(a: PendantTile, b: PendantTile): boolean {
  if (a.id === b.id) return false;
  return (
    a.col < b.col + b.w &&
    a.col + a.w > b.col &&
    a.row < b.row + b.h &&
    a.row + a.h > b.row
  );
}

function resolveCollisions(moved: PendantTile, all: PendantTile[]): PendantTile[] {
  const result = all.map((t) => (t.id === moved.id ? { ...moved } : { ...t }));
  let changed = true;
  let guard = 0;
  while (changed && guard < 40) {
    changed = false;
    guard += 1;
    for (let i = 0; i < result.length; i++) {
      for (let j = 0; j < result.length; j++) {
        if (i === j) continue;
        const a = result[i];
        const b = result[j];
        if (tilesOverlap(a, b)) {
          // Keep the actively moved tile fixed and push colliding tile down.
          if (b.id === moved.id) {
            a.row = b.row + b.h;
          } else {
            b.row = a.row + a.h;
          }
          changed = true;
        }
      }
    }
  }
  return result;
}

export const TileGrid: React.FC<TileGridProps> = ({
  layout,
  state,
  editMode,
  selectedTileId,
  inspectorStateTab,
  onSelectTile,
  onTilePress,
  onUpdateTiles,
  onDeleteTile,
  onAddTileAt,
}) => {
  const gridRef = useRef<HTMLDivElement>(null);
  const [draftTiles, setDraftTiles] = useState<PendantTile[] | null>(null);
  const activeTiles = draftTiles ?? layout.tiles;

  const maxRow = activeTiles.reduce((m, t) => Math.max(m, t.row + t.h), 0);
  const editRows = editMode ? Math.max(maxRow + 2, 4) : maxRow;

  const canRun = Boolean(state?.can_run_macros);

  const isTileDisabled = (tile: PendantTile): boolean => {
    if (tile.kind === "builtin" && tile.action === "reconnect") {
      return false;
    }
    if (!state?.connected) return true;
    if (tile.kind === "builtin") {
      if (
        tile.action === "cancel_job" ||
        tile.action === "pause_resume" ||
        tile.action === "clear_alarm" ||
        tile.action === "toggle_pointer_alignment"
      ) {
        return false;
      }
    }
    return !canRun;
  };

  const getCellMetrics = () => {
    const el = gridRef.current;
    if (!el) return { cellW: 80, cellH: ROW_HEIGHT + GAP };
    const rect = el.getBoundingClientRect();
    const cellW = (rect.width - GAP * (COLS - 1)) / COLS;
    return { cellW: cellW + GAP, cellH: ROW_HEIGHT + GAP };
  };

  const handleStartDrag = (tile: PendantTile, e: React.PointerEvent) => {
    e.preventDefault();
    const startX = e.clientX;
    const startY = e.clientY;
    const origCol = tile.col;
    const origRow = tile.row;
    const { cellW, cellH } = getCellMetrics();
    let latest = layout.tiles;

    const onMove = (ev: PointerEvent) => {
      const dx = Math.round((ev.clientX - startX) / cellW);
      const dy = Math.round((ev.clientY - startY) / cellH);
      const nextCol = Math.max(0, Math.min(COLS - tile.w, origCol + dx));
      const nextRow = Math.max(0, origRow + dy);
      if (nextCol !== tile.col || nextRow !== tile.row) {
        const moved: PendantTile = { ...tile, col: nextCol, row: nextRow };
        latest = resolveCollisions(moved, layout.tiles);
        setDraftTiles(latest);
      }
    };

    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      if (latest !== layout.tiles) {
        onUpdateTiles(latest);
      }
      setDraftTiles(null);
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
  };

  const handleStartResize = (tile: PendantTile, e: React.PointerEvent) => {
    e.preventDefault();
    const startX = e.clientX;
    const startY = e.clientY;
    const origW = tile.w;
    const origH = tile.h;
    const { cellW, cellH } = getCellMetrics();
    let latest = layout.tiles;

    const onMove = (ev: PointerEvent) => {
      const dw = Math.round((ev.clientX - startX) / cellW);
      const dh = Math.round((ev.clientY - startY) / cellH);
      const nextW = Math.max(1, Math.min(COLS - tile.col, origW + dw));
      const nextH = Math.max(1, Math.min(4, origH + dh));
      if (nextW !== tile.w || nextH !== tile.h) {
        const resized: PendantTile = { ...tile, w: nextW, h: nextH };
        latest = resolveCollisions(resized, layout.tiles);
        setDraftTiles(latest);
      }
    };

    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      if (latest !== layout.tiles) {
        onUpdateTiles(latest);
      }
      setDraftTiles(null);
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
  };

  return (
    <section className="tile-section" aria-label="Macros and actions">
      <div className="section-label-row">
        <span className="panel-title">
          {editMode ? "EDIT TILES (DRAG TO MOVE · CORNER TO RESIZE)" : "MACROS & ACTIONS"}
        </span>
      </div>

      <div
        ref={gridRef}
        className={`tile-grid ${editMode ? "tile-grid-editing" : ""}`}
        style={{
          gridTemplateRows: `repeat(${Math.max(editRows, 1)}, ${ROW_HEIGHT}px)`,
        }}
        onClick={(e) => {
          if (editMode && e.target === gridRef.current) {
            onSelectTile(null);
          }
        }}
      >
        {editMode &&
          Array.from({ length: editRows * COLS }).map((_, idx) => {
            const col = idx % COLS;
            const row = Math.floor(idx / COLS);
            const isOccupied = activeTiles.some(
              (t) =>
                col >= t.col &&
                col < t.col + t.w &&
                row >= t.row &&
                row < t.row + t.h,
            );
            if (isOccupied) return null;
            return (
              <button
                key={`slot-${col}-${row}`}
                type="button"
                className="grid-slot-guide"
                style={{
                  gridColumn: `${col + 1}`,
                  gridRow: `${row + 1}`,
                }}
                aria-label={`Add tile at column ${col + 1}, row ${row + 1}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onAddTileAt(col, row);
                }}
              >
                <span className="grid-slot-plus" aria-hidden="true">
                  +
                </span>
              </button>
            );
          })}

        {activeTiles.map((tile) => (
          <TileCard
            key={tile.id}
            tile={tile}
            state={state}
            editMode={editMode}
            selected={selectedTileId === tile.id}
            previewState={selectedTileId === tile.id ? inspectorStateTab : null}
            disabled={isTileDisabled(tile)}
            onPress={onTilePress}
            onSelect={(id) => onSelectTile(id)}
            onDelete={onDeleteTile}
            onStartDrag={handleStartDrag}
            onStartResize={handleStartResize}
          />
        ))}
      </div>
    </section>
  );
};
