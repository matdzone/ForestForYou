import { NavLink } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { useLanguage } from "../context/LanguageContext";

export default function NotFound() {
  const { t } = useLanguage();

  return (
    <AuthLayout title={t("pageNotFoundTitle")} intro={t("pageNotFoundText")}>
      <NavLink to="/" className="primary-btn">
        {t("backHome")}
      </NavLink>
    </AuthLayout>
  );
}
