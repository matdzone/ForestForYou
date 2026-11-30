import { useLanguage } from "../../../context/LanguageContext";
import { getLayerName, translatePlaceName } from "../formatters";

export default function StatusCard({ loading, layer, featureCount, county }) {
  const { t, language } = useLanguage();

  return (
    <div className="card status-card">
      <h3>{t("status")}</h3>
      <div className="status-main" role="status">
        {loading ? t("dataLoadingShort") : t("dataReady")}
      </div>
      <div className="status-sub">
        <span className="status-tag">{getLayerName(layer, language)}</span>
        <span className="status-tag">
          {t("objectCount")}: {featureCount}
        </span>
        {county && (
          <span className="status-tag">{translatePlaceName(county, language, "county")}</span>
        )}
      </div>
    </div>
  );
}
