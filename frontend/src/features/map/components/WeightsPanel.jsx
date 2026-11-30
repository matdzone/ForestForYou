import { useLanguage } from "../../../context/LanguageContext";
import { sumWeights, WEIGHT_FIELDS } from "../weights";

// The marks link the weights to the descriptions below them.
const LABELS = {
  restrictions: { key: "restrictions", mark: "*" },
  soil: { key: "soil", mark: "**" },
  road: { key: "roads", mark: "***" },
};

export default function WeightsPanel({ weights, inputs, onChange, onInputChange, onInputBlur }) {
  const { t } = useLanguage();
  const descriptions = t("weightDescriptions");
  const getLabel = (field) => `${t(LABELS[field].key)}${LABELS[field].mark}`;

  return (
    <div className="card weights-panel">
      <h3>{t("userWeights")}</h3>
      {WEIGHT_FIELDS.map((field) => (
        <div key={field} className="weight-block">
          <div className="label-row">
            <span>{getLabel(field)}</span>
          </div>
          <div className="weight-input-wrap">
            <input
              type="range"
              min="0"
              max="100"
              aria-label={t(LABELS[field].key)}
              value={weights[field]}
              onChange={(event) => onChange(field, event.target.value)}
            />
            <input
              className="weight-number"
              type="number"
              min="0"
              max="100"
              aria-label={t(LABELS[field].key)}
              value={inputs[field]}
              onChange={(event) => onInputChange(field, event.target.value)}
              onBlur={() => onInputBlur(field)}
            />
          </div>
        </div>
      ))}

      <div className="weight-sum">
        {t("weightsSum")}: <strong>{sumWeights(weights)}</strong> / 100
      </div>

      <div className="weight-descriptions">
        {WEIGHT_FIELDS.map((field) => (
          <p key={field}>
            <strong>{getLabel(field)}</strong> {descriptions[field]}
          </p>
        ))}
      </div>

      <div className="weight-note">{t("weightsNote")}</div>
    </div>
  );
}
