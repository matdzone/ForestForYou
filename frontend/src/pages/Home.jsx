import { useState } from "react";
import { useNavigate } from "react-router-dom";
import ConfirmDialog from "../components/ConfirmDialog";
import PageTopbar from "../components/PageTopbar";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { buildMapPath, formatPrice, PLANS } from "../features/plans/plans";
import { getPurchasedCounty } from "../services/storage";
import "./Home.css";

const TEAM_MEMBERS = [
  "Matas Kučas",
  "Mindaugas Matulaitis",
  "Giedrė Jansonaitė",
  "Simas Janulynas",
  "Kastautas Maižvila",
  "Ugnius Sasnauskas",
];
const MENTOR = "Prof. Rytis Maskeliūnas";

function PlanCard({ plan, purchased, blocked, cancelling, onOpenMap, onCancel, onChoose }) {
  const { t } = useLanguage();

  return (
    <article className={`plan-card ${purchased ? "purchased" : ""}`}>
      <span className="plan-chip">{purchased ? t("purchased") : t("plan")}</span>
      <h3>{t(plan.titleKey)}</h3>
      <p>{t(plan.descriptionKey)}</p>
      <div className="plan-price">
        {formatPrice(plan.price)}
        {plan.monthly && ` / ${t("monthPeriod")}`}
      </div>
      {purchased ? (
        <div className="purchased-plan-actions">
          <button type="button" className="primary-btn" onClick={onOpenMap}>
            {t("goToMap")}
          </button>
          <button
            type="button"
            className="cancel-plan-home-btn"
            onClick={onCancel}
            disabled={cancelling}
          >
            {cancelling ? t("processing") : t("cancelPlan")}
          </button>
        </div>
      ) : (
        <button
          type="button"
          className={blocked ? "disabled-btn" : "primary-btn"}
          onClick={onChoose}
          disabled={blocked}
        >
          {blocked ? t("currentPlanFirst") : t("choose")}
        </button>
      )}
    </article>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const { isAuthenticated, isPlanPurchased, hasActivePlan, activePlan, cancelActivePlan } =
    useAuth();
  const { t } = useLanguage();
  const [noticeKey, setNoticeKey] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [showCancelConfirm, setShowCancelConfirm] = useState(false);

  const handleChoose = (plan) => {
    navigate(isAuthenticated ? `/plan-access?plan=${plan.id}` : "/login");
  };

  const handleOpenMap = (plan) => {
    navigate(buildMapPath(plan.needsCounty ? getPurchasedCounty() : null));
  };

  const handleCancelPlan = async () => {
    setNoticeKey("");
    setCancelling(true);

    try {
      await cancelActivePlan();
      setNoticeKey("planCancelled");
    } catch {
      setNoticeKey("genericError");
    } finally {
      setCancelling(false);
      setShowCancelConfirm(false);
    }
  };

  return (
    <div className="home-page">
      <PageTopbar />

      <main className="home-main">
        <section className="home-card intro-card">
          <span className="section-chip">{t("heroChip")}</span>
          <h1 className="hero-title">
            Forest
            <span>ForYou</span>
          </h1>
          <p className="hero-subtitle">{t("heroSubtitle")}</p>
          <p className="hero-note">{t("heroNote")}</p>
        </section>

        <section className="home-card about-card" id="about-project">
          <h2>{t("aboutProject")}</h2>
          <p>{t("aboutProjectText")}</p>
        </section>

        <section className="plans-section">
          <h2 className="plans-title">{t("choosePlan")}</h2>
          {noticeKey && (
            <div className="plans-notice" role="status">
              {t(noticeKey)}
            </div>
          )}
          <div className="plans-grid">
            {PLANS.map((plan) => {
              const purchased = isAuthenticated && isPlanPurchased(plan.id);

              return (
                <PlanCard
                  key={plan.id}
                  plan={plan}
                  purchased={purchased}
                  blocked={isAuthenticated && hasActivePlan && !purchased && activePlan !== plan.id}
                  cancelling={cancelling}
                  onOpenMap={() => handleOpenMap(plan)}
                  onCancel={() => setShowCancelConfirm(true)}
                  onChoose={() => handleChoose(plan)}
                />
              );
            })}
          </div>
        </section>

        {showCancelConfirm && (
          <ConfirmDialog
            title={t("cancelPlanTitle")}
            text={t("cancelPlanText")}
            cancelLabel={t("keepPlan")}
            confirmLabel={cancelling ? t("processing") : t("confirmCancelPlan")}
            disabled={cancelling}
            onCancel={() => setShowCancelConfirm(false)}
            onConfirm={handleCancelPlan}
          />
        )}

        <section className="team-section">
          <div className="home-card team-card">
            <h2>{t("teamMembers")}</h2>
            <div className="team-list">
              {TEAM_MEMBERS.map((name) => (
                <span key={name}>{name}</span>
              ))}
            </div>
          </div>

          <div className="home-card mentor-card">
            <h2>{t("mentor")}</h2>
            <p>{MENTOR}</p>
          </div>
        </section>
      </main>
    </div>
  );
}
