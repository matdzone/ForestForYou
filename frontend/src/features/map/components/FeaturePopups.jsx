import { useRef } from "react";
import { useLanguage } from "../../../context/LanguageContext";
import { getFeaturePopupRows } from "../formatters";

// Point of a popup card that its connector line leads to.
const CONNECTOR_OFFSET = { x: 165, y: 42 };

function PopupConnectorLines({ popups }) {
  return (
    <svg className="feature-popup-lines" aria-hidden="true">
      {popups.map(({ id, anchorPoint, offset }) => (
        <g key={id}>
          <line
            x1={anchorPoint.x}
            y1={anchorPoint.y}
            x2={anchorPoint.x + offset.x + CONNECTOR_OFFSET.x}
            y2={anchorPoint.y + offset.y + CONNECTOR_OFFSET.y}
          />
          <circle cx={anchorPoint.x} cy={anchorPoint.y} r="4" />
        </g>
      ))}
    </svg>
  );
}

function DraggablePopup({ popup, content, closeLabel, onMove, onClose }) {
  const dragRef = useRef(null);
  const { anchorPoint, offset } = popup;

  const handlePointerDown = (event) => {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      startOffset: offset,
    };
  };

  const handlePointerMove = (event) => {
    const drag = dragRef.current;
    if (drag?.pointerId !== event.pointerId) return;
    event.preventDefault();
    event.stopPropagation();

    onMove({
      x: drag.startOffset.x + event.clientX - drag.startX,
      y: drag.startOffset.y + event.clientY - drag.startY,
    });
  };

  const handlePointerUp = (event) => {
    event.stopPropagation();
    if (dragRef.current?.pointerId === event.pointerId) {
      dragRef.current = null;
    }
  };

  return (
    <div
      className="feature-popup-card"
      role="dialog"
      aria-label={content.title}
      style={{
        left: anchorPoint.x + offset.x,
        top: anchorPoint.y + offset.y,
      }}
    >
      <div
        className="feature-popup-header"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        <strong>{content.title}</strong>
        <button
          className="feature-popup-close"
          type="button"
          onPointerDown={(event) => {
            event.preventDefault();
            event.stopPropagation();
          }}
          onClick={onClose}
          aria-label={closeLabel}
        >
          ×
        </button>
      </div>
      <div className="feature-popup-content">
        {content.rows.map((row) => (
          <div
            className={`feature-popup-row ${row.spacing === "after" ? "has-spacing" : ""}`}
            key={row.label}
          >
            <div>
              <strong>{row.label}:</strong> {row.value}
            </div>
            {row.detail && (
              <div>
                {row.detailLabel ? `${row.detailLabel}: ` : ""}
                {row.detail}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function FeaturePopups({ popups, isMobile, onMove, onClose }) {
  const { t, language } = useLanguage();

  if (popups.length === 0) return null;

  return (
    <div className="feature-popup-layer">
      {!isMobile && <PopupConnectorLines popups={popups} />}
      {popups.map((popup) => (
        <DraggablePopup
          key={popup.id}
          popup={popup}
          content={getFeaturePopupRows(popup.feature.properties || {}, language)}
          closeLabel={t("close")}
          onMove={(offset) => onMove(popup.id, offset)}
          onClose={() => onClose(popup.id)}
        />
      ))}
    </div>
  );
}
