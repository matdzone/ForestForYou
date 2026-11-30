import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { translatePlaceName } from "../features/map/formatters";
import { buildMapPath } from "../features/plans/plans";
import { getPurchasedCounty } from "../services/storage";
import LanguageSelector from "./LanguageSelector";

function getNavLinkClass({ isActive }) {
  return isActive ? "nav-link active" : "nav-link";
}

export default function PageTopbar() {
  const navigate = useNavigate();
  const { isAuthenticated, hasActivePlan, purchasedPlans, logout } = useAuth();
  const { language, t } = useLanguage();

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const planCounty = purchasedPlans.includes("county_day") ? getPurchasedCounty() : null;

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <NavLink to="/" className="brand">
          <svg className="brand-tree-icon" viewBox="0 0 64 72" aria-hidden="true">
            <path d="M32 4 57 39H43l14 20H38v10H26V59H7l14-20H7L32 4Zm0 14L20 35h9L18 51h10v-9h8v9h10L35 35h9L32 18Z" />
            <path d="M32 18v51" />
          </svg>
          <div className="brand-text">
            <span className="brand-title">
              <span className="brand-title-forest">Forest</span>
              <span className="brand-title-foryou">ForYou</span>
            </span>
          </div>
        </NavLink>

        <nav className="topbar-nav">
          {isAuthenticated && hasActivePlan && (
            <NavLink to={buildMapPath(planCounty)} className={getNavLinkClass}>
              {t("navMap")}
              {planCounty && ` (${translatePlaceName(planCounty, language, "county")})`}
            </NavLink>
          )}

          {!isAuthenticated ? (
            <>
              <NavLink to="/register" className={getNavLinkClass}>
                {t("register")}
              </NavLink>
              <NavLink to="/login" className={getNavLinkClass}>
                {t("login")}
              </NavLink>
            </>
          ) : (
            <button type="button" onClick={handleLogout} className="nav-link nav-button">
              {t("logout")}
            </button>
          )}

          <NavLink to="/" className={getNavLinkClass}>
            {t("home")}
          </NavLink>

          <LanguageSelector />
        </nav>
      </div>
    </header>
  );
}
