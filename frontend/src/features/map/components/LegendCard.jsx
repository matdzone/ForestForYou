import { useLanguage } from "../../../context/LanguageContext";
import { formatScoreRange, SCORE_CLASSES } from "../scoreClasses";

export default function LegendCard() {
  const { t } = useLanguage();

  return (
    <div className="card legend-card">
      <h3>{t("legend")}</h3>
      <div className="legend">
        {SCORE_CLASSES.map((scoreClass) => (
          <div className="legend-row" key={scoreClass.labelKey}>
            <div className="legend-left">
              <span className="legend-box" style={{ background: scoreClass.color }} />
              <span>{t(scoreClass.labelKey)}</span>
            </div>
            <span className="legend-score">{formatScoreRange(scoreClass)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
