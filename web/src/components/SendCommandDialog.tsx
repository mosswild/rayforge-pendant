import React, { useEffect, useRef, useState } from "react";

const HISTORY_KEY = "rayforge_pendant_gcode_history";
const MAX_HISTORY = 6;

function loadHistory(): string[] {
  try {
    const raw = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function saveHistory(items: string[]): void {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, MAX_HISTORY)));
  } catch {
    // Ignore storage quota errors
  }
}

interface SendCommandDialogProps {
  open: boolean;
  onCancel: () => void;
  onSend: (command: string) => void;
}

export const SendCommandDialog: React.FC<SendCommandDialogProps> = ({
  open,
  onCancel,
  onSend,
}) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [command, setCommand] = useState("");
  const [history, setHistory] = useState<string[]>(() => loadHistory());

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
      window.setTimeout(() => textareaRef.current?.focus(), 30);
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  const submit = () => {
    const trimmed = command.trim();
    if (!trimmed) return;
    const nextHistory = [trimmed, ...history.filter((h) => h !== trimmed)].slice(
      0,
      MAX_HISTORY,
    );
    setHistory(nextHistory);
    saveHistory(nextHistory);
    setCommand("");
    onSend(trimmed);
  };

  return (
    <dialog
      ref={dialogRef}
      className="confirm-dialog gcode-dialog"
      aria-labelledby="gcode-dialog-title"
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
    >
      <h1 id="gcode-dialog-title" className="confirm-title">
        Send G-code Command
      </h1>
      <p className="confirm-body">
        Enter one or more G-code lines to run directly on the active machine.
      </p>

      <form
        className="gcode-form"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={textareaRef}
          className="gcode-textarea"
          rows={3}
          value={command}
          onChange={(e) => setCommand(e.target.value)}
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
              e.preventDefault();
              submit();
            }
          }}
          placeholder={"e.g. G92 X0 Y0\nG0 X10 Y10 F3000"}
          autoCapitalize="characters"
          autoCorrect="off"
          spellCheck={false}
          aria-label="G-code command"
        />

        {history.length > 0 && (
          <div className="gcode-history" aria-label="Recent commands">
            {history.map((item) => (
              <button
                key={item}
                type="button"
                className="gcode-chip"
                onClick={() => setCommand(item)}
                title={item}
              >
                {item.replace(/\s+/g, " · ")}
              </button>
            ))}
          </div>
        )}

        <div className="confirm-actions">
          <button
            type="button"
            className="confirm-btn confirm-cancel"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="submit"
            className="confirm-btn gcode-send"
            disabled={!command.trim()}
          >
            Send
          </button>
        </div>
      </form>
    </dialog>
  );
};
