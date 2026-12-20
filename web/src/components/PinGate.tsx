import React, { useEffect, useRef, useState } from "react";

interface PinGateProps {
  open: boolean;
  error: string;
  onSubmit: (pin: string) => void;
}

export const PinGate: React.FC<PinGateProps> = ({ open, error, onSubmit }) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [pin, setPin] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (pin.trim()) {
      onSubmit(pin.trim());
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="pin-dialog"
      aria-labelledby="pin-dialog-title"
      onCancel={(e) => e.preventDefault()}
    >
      <h1 id="pin-dialog-title" className="pin-title">
        Rayforge Pendant PIN
      </h1>
      <p className="pin-subtitle">
        Enter the access PIN configured in Rayforge Preferences.
      </p>
      <form onSubmit={handleSubmit} className="pin-form">
        <input
          type="password"
          inputMode="text"
          autoComplete="current-password"
          autoFocus
          value={pin}
          onChange={(e) => setPin(e.target.value)}
          placeholder="Access PIN / Token"
          className="pin-input"
          aria-label="Access PIN"
        />
        {error && <p className="pin-error">{error}</p>}
        <button type="submit" className="pin-submit">
          Unlock Pendant
        </button>
      </form>
    </dialog>
  );
};
