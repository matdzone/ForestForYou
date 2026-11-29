import { useEffect, useId, useRef } from "react";

export default function ConfirmDialog({
  title,
  text,
  cancelLabel,
  confirmLabel,
  disabled,
  onCancel,
  onConfirm,
}) {
  const titleId = useId();
  const textId = useId();
  const cancelRef = useRef(null);

  // Move the focus into the dialog and give it back when the dialog is closed.
  useEffect(() => {
    const previouslyFocused = document.activeElement;
    cancelRef.current?.focus();
    return () => previouslyFocused?.focus?.();
  }, []);

  const handleKeyDown = (event) => {
    if (event.key === "Escape" && !disabled) {
      onCancel();
    }
  };

  return (
    <div className="confirm-backdrop" role="presentation" onKeyDown={handleKeyDown}>
      <div
        className="confirm-dialog"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={textId}
      >
        <h3 id={titleId}>{title}</h3>
        <p id={textId}>{text}</p>
        <div className="confirm-actions">
          <button
            ref={cancelRef}
            type="button"
            className="secondary-btn"
            onClick={onCancel}
            disabled={disabled}
          >
            {cancelLabel}
          </button>
          <button type="button" className="danger-btn" onClick={onConfirm} disabled={disabled}>
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
