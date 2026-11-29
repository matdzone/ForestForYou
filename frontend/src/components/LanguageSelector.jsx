import { useLanguage } from "../context/LanguageContext";

function BritishFlag() {
  return (
    <span className="language-flag flag-gb" aria-hidden="true">
      <svg viewBox="0 0 60 36" focusable="false">
        <rect width="60" height="36" fill="#012169" />
        <path d="M0 0 60 36M60 0 0 36" stroke="#fff" strokeWidth="8" />
        <path d="M0 0 60 36M60 0 0 36" stroke="#C8102E" strokeWidth="4" />
        <path d="M30 0v36M0 18h60" stroke="#fff" strokeWidth="12" />
        <path d="M30 0v36M0 18h60" stroke="#C8102E" strokeWidth="7" />
      </svg>
    </span>
  );
}

function LithuanianFlag() {
  return <span className="language-flag flag-lt" aria-hidden="true" />;
}

const LANGUAGES = [
  { code: "lt", label: "LT", flag: <LithuanianFlag /> },
  { code: "en", label: "EN", flag: <BritishFlag /> },
];

export default function LanguageSelector() {
  const { language, setLanguage, t } = useLanguage();

  return (
    <div className="language-selector" role="group" aria-label={t("languageSelector")}>
      {LANGUAGES.map(({ code, label, flag }) => (
        <button
          key={code}
          type="button"
          className={`language-choice ${language === code ? "active" : ""}`}
          aria-pressed={language === code}
          onClick={() => setLanguage(code)}
        >
          {flag}
          <span className="language-label">{label}</span>
        </button>
      ))}
    </div>
  );
}
