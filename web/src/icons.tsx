import React from "react";

export const ICON_NAMES = [
  "crosshair",
  "crosshair-off",
  "crosshair-zero",
  "origin",
  "fan",
  "park",
  "home",
  "pointer",
  "frame",
  "send",
  "pause",
  "lock",
  "bolt",
  "terminal",
  "camera",
] as const;

export const ACCENT_COLORS = [
  "#38bdf8", // Sky
  "#14b8a6", // Teal
  "#22c55e", // Green
  "#f59e0b", // Amber
  "#ef4444", // Red
  "#a855f7", // Purple
  "#64748b", // Slate
  "#475569", // Dim Slate
] as const;

interface IconProps {
  name: string;
  size?: number;
  className?: string;
}

export const TileIcon: React.FC<IconProps> = ({ name, size = 24, className }) => {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    className,
    "aria-hidden": true,
  };

  switch (name) {
    case "crosshair":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="7" />
          <circle cx="12" cy="12" r="1.5" fill="currentColor" />
          <line x1="12" y1="2" x2="12" y2="6" />
          <line x1="12" y1="18" x2="12" y2="22" />
          <line x1="2" y1="12" x2="6" y2="12" />
          <line x1="18" y1="12" x2="22" y2="12" />
        </svg>
      );
    case "crosshair-off":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="7" strokeDasharray="3 3" />
          <line x1="3" y1="3" x2="21" y2="21" />
          <line x1="12" y1="2" x2="12" y2="5" />
          <line x1="12" y1="19" x2="12" y2="22" />
        </svg>
      );
    case "crosshair-zero":
    case "origin":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="8" />
          <circle cx="12" cy="12" r="2.5" />
          <line x1="12" y1="2" x2="12" y2="7" />
          <line x1="12" y1="17" x2="12" y2="22" />
          <line x1="2" y1="12" x2="7" y2="12" />
          <line x1="17" y1="12" x2="22" y2="12" />
        </svg>
      );
    case "fan":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="2" />
          <path d="M12 10C12 6 15 3 17 5C19 7 16 10 14 11" />
          <path d="M14 12C18 12 21 15 19 17C17 19 14 16 13 14" />
          <path d="M12 14C12 18 9 21 7 19C5 17 8 14 10 13" />
          <path d="M10 12C6 12 3 9 5 7C7 5 10 8 11 10" />
        </svg>
      );
    case "park":
      return (
        <svg {...common}>
          <rect x="4" y="4" width="16" height="16" rx="3" />
          <line x1="9" y1="15" x2="16" y2="8" />
          <polyline points="10 8 16 8 16 14" />
        </svg>
      );
    case "home":
      return (
        <svg {...common}>
          <path d="M3 11L12 3L21 11" />
          <path d="M5 10V20H19V10" />
          <path d="M10 20V14H14V20" />
        </svg>
      );
    case "pointer":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="2.5" fill="currentColor" />
          <line x1="12" y1="3" x2="12" y2="7" />
          <line x1="12" y1="17" x2="12" y2="21" />
          <line x1="3" y1="12" x2="7" y2="12" />
          <line x1="17" y1="12" x2="21" y2="12" />
          <line x1="5.6" y1="5.6" x2="8.4" y2="8.4" />
          <line x1="15.6" y1="15.6" x2="18.4" y2="18.4" />
          <line x1="18.4" y1="5.6" x2="15.6" y2="8.4" />
          <line x1="8.4" y1="15.6" x2="5.6" y2="18.4" />
        </svg>
      );
    case "frame":
      return (
        <svg {...common}>
          <path d="M4 8V5a1 1 0 0 1 1-1h3" />
          <path d="M16 4h3a1 1 0 0 1 1 1v3" />
          <path d="M20 16v3a1 1 0 0 1-1 1h-3" />
          <path d="M8 20H5a1 1 0 0 1-1-1v-3" />
          <rect x="8" y="8" width="8" height="8" strokeDasharray="2 2" />
        </svg>
      );
    case "send":
      return (
        <svg {...common}>
          <polygon points="5 4 20 12 5 20 8 12 5 4" fill="currentColor" />
        </svg>
      );
    case "pause":
      return (
        <svg {...common}>
          <rect x="6" y="4" width="4" height="16" rx="1" />
          <rect x="14" y="4" width="4" height="16" rx="1" />
        </svg>
      );
    case "lock":
      return (
        <svg {...common}>
          <rect x="5" y="11" width="14" height="9" rx="2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" />
        </svg>
      );
    case "terminal":
      return (
        <svg {...common}>
          <rect x="3" y="4" width="18" height="16" rx="2" />
          <polyline points="7 10 10 13 7 16" />
          <line x1="12" y1="16" x2="17" y2="16" />
        </svg>
      );
    case "camera":
      return (
        <svg {...common}>
          <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
          <circle cx="12" cy="13" r="4" />
        </svg>
      );
    case "bed-preview":
      return (
        <svg {...common}>
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <line x1="3" y1="9" x2="21" y2="9" strokeOpacity="0.45" />
          <line x1="3" y1="15" x2="21" y2="15" strokeOpacity="0.45" />
          <line x1="9" y1="3" x2="9" y2="21" strokeOpacity="0.45" />
          <line x1="15" y1="3" x2="15" y2="21" strokeOpacity="0.45" />
          <rect x="8" y="8" width="8" height="8" rx="1" fill="currentColor" fillOpacity="0.28" />
        </svg>
      );
    default:
      return (
        <svg {...common}>
          <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
        </svg>
      );
  }
};
