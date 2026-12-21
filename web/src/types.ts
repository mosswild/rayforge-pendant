export interface MacroInfo {
  uid: string;
  name: string;
  code: string[];
  enabled: boolean;
}

export interface TileVisualState {
  icon: string;
  color: string;
  label: string;
}

export type BuiltinAction =
  | "toggle_pointer_alignment"
  | "toggle_focus_laser"
  | "frame"
  | "frame_outline"
  | "frame_overscan"
  | "frame_outline_overscan"
  | "pointer_dry_run"
  | "home_all"
  | "home_x"
  | "home_y"
  | "home_z"
  | "move_to_origin"
  | "zero_origin"
  | "clear_alarm"
  | "reconnect"
  | "send_job"
  | "send_command"
  | "pause_resume"
  | "cancel_job";

export interface BaseTile {
  id: string;
  col: number;
  row: number;
  w: number;
  h: number;
  show_label: boolean;
}

export interface MacroTile extends BaseTile {
  kind: "macro";
  macro_uid: string;
  label: string;
  icon: string;
  color: string;
}

export interface ToggleMacroTile extends BaseTile {
  kind: "toggle_macro";
  on_macro_uid: string;
  off_macro_uid: string;
  on_state: TileVisualState;
  off_state: TileVisualState;
}

export interface BuiltinTile extends BaseTile {
  kind: "builtin";
  action: BuiltinAction;
  label?: string;
  icon?: string;
  color?: string;
  on_state?: TileVisualState;
  off_state?: TileVisualState;
}

export type PendantTile = MacroTile | ToggleMacroTile | BuiltinTile;

export interface PendantLayout {
  columns: number;
  jog_collapsed: boolean;
  tiles: PendantTile[];
}

export interface JobProgress {
  percent: number | null;
  elapsed_seconds: number | null;
  eta_seconds: number | null;
}

export interface MachineState {
  machine_uid: string;
  machine_name: string;
  connected: boolean;
  status: string;
  can_run_macros: boolean;
  pointer_alignment_enabled: boolean;
  focus_laser_enabled?: boolean;
  position: { x: number; y: number; z: number };
  job_progress?: JobProgress | null;
  macros: MacroInfo[];
  toggle_states: Record<string, boolean>;
}

export interface ServerPayload {
  state: MachineState;
  layout: PendantLayout;
  webcam_enabled: boolean;
  auth_required: boolean;
}
