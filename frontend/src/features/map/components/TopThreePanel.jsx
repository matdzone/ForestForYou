import { useLanguage } from "../../../context/LanguageContext";
import { translateForestType, translatePlaceName } from "../formatters";

export default function TopThreePanel({ items, onShow }) {
  const { t, language } = useLanguage();

  return (
    <div className="card top3-panel">
      <h3>{t("top3")}</h3>
      {items.length === 0 ? (
        <div className="top3-score">{t("noTop3")}</div>
      ) : (
        <div className="top3-list">
          {items.map((item) => (
            <div className="top3-item" key={item.rank}>
              <div className="top3-rank">{item.rank}</div>
              <div className="top3-content">
                <div className="top3-title">
                  {item.rank} {t("rank")} - {translateForestType(item.forestType, language)},{" "}
                  {translatePlaceName(item.municipality, language, "municipality")},{" "}
                  {translatePlaceName(item.county, language, "county")}
                </div>
                <div className="top3-score">
                  {t("index")}: <strong>{item.score.toFixed(2)}</strong>
                </div>
                <button type="button" className="top3-btn" onClick={() => onShow(item.feature)}>
                  {t("openOnMap")}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
