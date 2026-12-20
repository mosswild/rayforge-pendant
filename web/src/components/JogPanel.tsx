import React, { useState } from "react";

const STEP_SIZES = [0.1, 1, 10, 100] as const;

interface JogPanelProps {
  collapsed: boolean;
  disabled: boolean;
  position: { x: number; y: number; z: number };
  onToggleCollapse: () => void;
  onJog: (axis: "X" | "Y" | "Z", distance: number) => void;
}

/**
 * Generates an SVG annular wedge path centered at (cx, cy) from angle a0 to a1 (degrees).
 * 0° = 3 o'clock, angles increase clockwise.
 */
function wedgePath(
  cx: number,
  cy: number,
  rInner: number,
  rOuter: number,
  a0Deg: number,
  a1Deg: number,
): string {
  const rad = (deg: number) => (deg * Math.PI) / 180;
  const x1 = cx + rOuter * Math.cos(rad(a0Deg));
  const y1 = cy + rOuter * Math.sin(rad(a0Deg));
  const x2 = cx + rOuter * Math.cos(rad(a1Deg));
  const y2 = cy + rOuter * Math.sin(rad(a1Deg));
  const x3 = cx + rInner * Math.cos(rad(a1Deg));
  const y3 = cy + rInner * Math.sin(rad(a1Deg));
  const x4 = cx + rInner * Math.cos(rad(a0Deg));
  const y4 = cy + rInner * Math.sin(rad(a0Deg));
  return [
    `M ${x1.toFixed(2)} ${y1.toFixed(2)}`,
    `A ${rOuter} ${rOuter} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`,
    `L ${x3.toFixed(2)} ${y3.toFixed(2)}`,
    `A ${rInner} ${rInner} 0 0 0 ${x4.toFixed(2)} ${y4.toFixed(2)}`,
    "Z",
  ].join(" ");
}

const WEDGES: {
  id: string;
  axis: "X" | "Y";
  sign: 1 | -1;
  label: string;
  a0: number;
  a1: number;
  chevron: string;
}[] = [
  {
    id: "y-plus",
    axis: "Y",
    sign: 1,
    label: "Jog Y plus",
    a0: -133,
    a1: -47,
    chevron: "M 72 28 L 80 20 L 88 28",
  },
  {
    id: "x-plus",
    axis: "X",
    sign: 1,
    label: "Jog X plus",
    a0: -43,
    a1: 43,
    chevron: "M 132 72 L 140 80 L 132 88",
  },
  {
    id: "y-minus",
    axis: "Y",
    sign: -1,
    label: "Jog Y minus",
    a0: 47,
    a1: 133,
    chevron: "M 72 132 L 80 140 L 88 132",
  },
  {
    id: "x-minus",
    axis: "X",
    sign: -1,
    label: "Jog X minus",
    a0: 137,
    a1: 223,
    chevron: "M 28 72 L 20 80 L 28 88",
  },
];

export const JogPanel: React.FC<JogPanelProps> = ({
  collapsed,
  disabled,
  position,
  onToggleCollapse,
  onJog,
}) => {
  const [step, setStep] = useState<number>(10);

  return (
    <section className="panel jog-panel" aria-label="Jog controls">
      <button
        type="button"
        className={`panel-header-btn ${collapsed ? "is-collapsed" : "is-expanded"}`}
        onClick={onToggleCollapse}
        aria-expanded={!collapsed}
      >
        <span className="panel-title">JOG</span>
        <span className="coord-readout">
          X {position.x.toFixed(1)} · Y {position.y.toFixed(1)} · Z {position.z.toFixed(1)}
        </span>
        <span className="collapse-pill" aria-hidden="true">
          <span>{collapsed ? "Show" : "Hide"}</span>
          <svg
            className={`chevron-svg ${collapsed ? "collapsed" : ""}`}
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </span>
      </button>

      {!collapsed && (
        <div className="jog-body jog-compact-row">
          {/* Option A: Circular segmented CNC ring pad */}
          <div className="xy-ring-wrap" role="group" aria-label="XY jog ring">
            <svg
              className={`xy-ring-svg ${disabled ? "is-disabled" : ""}`}
              viewBox="0 0 160 160"
              aria-hidden="false"
            >
              <defs>
                <radialGradient id="ringBg" cx="50%" cy="35%" r="65%">
                  <stop offset="0%" stopColor="#26303d" />
                  <stop offset="100%" stopColor="#181f28" />
                </radialGradient>
                <radialGradient id="hubBg" cx="50%" cy="35%" r="70%">
                  <stop offset="0%" stopColor="#141a22" />
                  <stop offset="100%" stopColor="#0d1117" />
                </radialGradient>
              </defs>

              {/* Outer ring housing */}
              <circle
                cx="80"
                cy="80"
                r="78"
                fill="#0d1117"
                stroke="#2b3441"
                strokeWidth="1.5"
              />

              {WEDGES.map((w) => (
                <g
                  key={w.id}
                  className="ring-wedge"
                  role="button"
                  tabIndex={disabled ? -1 : 0}
                  aria-disabled={disabled}
                  aria-label={`${w.label} ${step} mm`}
                  onClick={() => {
                    if (!disabled) onJog(w.axis, w.sign * step);
                  }}
                  onKeyDown={(e) => {
                    if (!disabled && (e.key === "Enter" || e.key === " ")) {
                      e.preventDefault();
                      onJog(w.axis, w.sign * step);
                    }
                  }}
                >
                  <path
                    className="ring-wedge-shape"
                    d={wedgePath(80, 80, 31, 75, w.a0, w.a1)}
                    fill="url(#ringBg)"
                    stroke="#2b3441"
                    strokeWidth="1"
                  />
                  <path
                    className="ring-wedge-chevron"
                    d={w.chevron}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </g>
              ))}

              {/* Recessed XY hub */}
              <circle
                cx="80"
                cy="80"
                r="26"
                fill="url(#hubBg)"
                stroke="#2b3441"
                strokeWidth="1.2"
              />
              <text
                x="80"
                y="84"
                textAnchor="middle"
                className="ring-hub-label"
              >
                XY
              </text>
            </svg>
          </div>

          {/* Option A: Smooth vertical Z+/Z- pill rocker */}
          <div className="z-rocker" role="group" aria-label="Z jog rocker">
            <button
              type="button"
              className="z-rocker-btn z-rocker-top"
              disabled={disabled}
              onClick={() => onJog("Z", step)}
              aria-label={`Jog Z plus ${step} mm`}
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.6"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <polyline points="18 15 12 9 6 15" />
              </svg>
              <span>Z+</span>
            </button>
            <div className="z-rocker-divider" aria-hidden="true" />
            <button
              type="button"
              className="z-rocker-btn z-rocker-bottom"
              disabled={disabled}
              onClick={() => onJog("Z", -step)}
              aria-label={`Jog Z minus ${step} mm`}
            >
              <span>Z−</span>
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.6"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <polyline points="6 9 12 15 18 9" />
              </svg>
            </button>
          </div>

          {/* Option D: Compact side step selector */}
          <div className="step-col" role="radiogroup" aria-label="Jog step size (mm)">
            <span className="step-col-unit">STEP (mm)</span>
            {STEP_SIZES.map((val) => (
              <button
                key={val}
                type="button"
                role="radio"
                aria-checked={step === val}
                className={`step-pill ${step === val ? "active" : ""}`}
                onClick={() => setStep(val)}
              >
                {val}
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
};
