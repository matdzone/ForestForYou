import { Navigate, useSearchParams } from "react-router-dom";
import "leaflet/dist/leaflet.css";
import PageTopbar from "../components/PageTopbar";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import MapView from "../features/map/components/MapView";
import "./MapPage.css";

export default function MapPage() {
  const { isAuthenticated, hasActivePlan, loading } = useAuth();
  const { t } = useLanguage();
  const [searchParams] = useSearchParams();

  if (loading) {
    return <div className="loading">{t("mapAccessCheck")}</div>;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (!hasActivePlan) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="content">
      <PageTopbar />
      <MapView county={searchParams.get("county") || ""} />
    </div>
  );
}
