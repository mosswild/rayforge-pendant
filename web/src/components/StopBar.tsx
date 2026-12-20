import React from "react";

interface StopBarProps {
  disabled: boolean;
  active: boolean;
  onStop: () => void;
}

export const StopBar: React.FC<StopBarProps> = ({ disabled, active, onStop }) => {
  return (
    <div className="stop-bar-wrap">
      <button
        type="button"
        className={`stop-btn ${active ? "stop-btn-active" : "stop-btn-idle"}`}
        disabled={disabled}
        onClick={onStop}
      >
        STOP JOB
      </button>
    </div>
  );
};
