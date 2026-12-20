import React, { useEffect, useRef } from "react";

interface SendJobDialogProps {
  open: boolean;
  machineName: string;
  onCancel: () => void;
  onConfirm: () => void;
}

export const SendJobDialog: React.FC<SendJobDialogProps> = ({
  open,
  machineName,
  onCancel,
  onConfirm,
}) => {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      className="confirm-dialog"
      aria-labelledby="send-job-dialog-title"
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
    >
      <h1 id="send-job-dialog-title" className="confirm-title">
        Start job on {machineName}?
      </h1>
      <p className="confirm-body">
        Verify the enclosure is closed, material is focused, and exhaust / air
        assist is ready before firing the laser.
      </p>
      <div className="confirm-actions">
        <button
          type="button"
          className="confirm-btn confirm-cancel"
          autoFocus
          onClick={onCancel}
        >
          Cancel
        </button>
        <button
          type="button"
          className="confirm-btn confirm-start"
          onClick={onConfirm}
        >
          Start Job
        </button>
      </div>
    </dialog>
  );
};
