import { useLanguage } from "../context/LanguageContext";

export default function ErrorFallback() {
  const { t } = useLanguage();

  return (
    <div className="auth-page">
      <main className="auth-content">
        <div className="auth-card auth-card--reset" role="alert">
          <h1>{t("unexpectedErrorTitle")}</h1>
          <p>{t("unexpectedErrorText")}</p>
          <button type="button" className="primary-btn" onClick={() => window.location.reload()}>
            {t("reloadPage")}
          </button>
        </div>
      </main>
    </div>
  );
}
