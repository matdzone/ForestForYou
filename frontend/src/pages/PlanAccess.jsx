import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import PageTopbar from "../components/PageTopbar";
import StripePayment from "../components/StripePayment";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { translatePlaceName } from "../features/map/formatters";
import { buildMapPath, formatPrice, getPlan } from "../features/plans/plans";
import { fetchCounties } from "../services/mapApi";
import { storePurchasedCounty } from "../services/storage";
import "./PlanAccess.css";

function CountySelect({ counties, loading, value, onChange }) {
  const { t, language } = useLanguage();

  return (
    <div className="municipality-select-block">
      <label htmlFor="county">{t("selectCounty")}</label>
      <select
        id="county"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={loading || counties.length === 0}
      >
        {counties.map((county) => (
          <option key={county} value={county}>
            {translatePlaceName(county, language, "county")}
          </option>
        ))}
      </select>
      {loading && <span className="helper-text">{t("loadingCounties")}</span>}
    </div>
  );
}

export default function PlanAccess() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { t } = useLanguage();
  const { recordPurchase, isPlanPurchased, hasActivePlan, activePlan } = useAuth();
  const [counties, setCounties] = useState([]);
  const [loadingCounties, setLoadingCounties] = useState(true);
  const [selectedCounty, setSelectedCounty] = useState("");
  const [paymentSuccess, setPaymentSuccess] = useState(false);
  const [errorKey, setErrorKey] = useState(null);

  const plan = getPlan(searchParams.get("plan"));
  const needsCounty = Boolean(plan.needsCounty);
  const alreadyPurchased = isPlanPurchased(plan.id);
  const blockedByOtherPlan = hasActivePlan && activePlan !== plan.id && !alreadyPurchased;

  useEffect(() => {
    if (!needsCounty) return undefined;

    let active = true;

    fetchCounties()
      .then((items) => {
        if (!active) return;
        setCounties(items);
        setSelectedCounty((current) => current || items[0] || "");
      })
      .catch(() => {
        if (active) setErrorKey("genericError");
      })
      .finally(() => {
        if (active) setLoadingCounties(false);
      });

    return () => {
      active = false;
    };
  }, [needsCounty]);

  const handlePaymentSuccess = async (paymentIntent) => {
    try {
      await recordPurchase(plan.id, paymentIntent.id);

      setPaymentSuccess(true);
      setErrorKey(null);

      if (needsCounty && selectedCounty) {
        storePurchasedCounty(selectedCounty);
      }
    } catch {
      setErrorKey("paymentRecordedError");
    }
  };

  const handlePaymentError = () => {
    setErrorKey("paymentFailed");
    setPaymentSuccess(false);
  };

  const errorMessage = errorKey && (
    <div className="payment-error" role="alert">
      <p>{t(errorKey)}</p>
    </div>
  );

  const renderCheckout = () => {
    if (alreadyPurchased || paymentSuccess) {
      return (
        <div className="payment-success">
          <p>{t(alreadyPurchased ? "alreadyPurchasedText" : "paymentSuccess")}</p>
          <button
            type="button"
            className="primary-btn"
            onClick={() => navigate(buildMapPath(needsCounty ? selectedCounty : null))}
          >
            {t("goToMap")}
          </button>
        </div>
      );
    }

    if (blockedByOtherPlan) {
      return (
        <div className="payment-error neutral">
          <p>{t("activePlanBlocks")}</p>
        </div>
      );
    }

    return (
      <>
        {needsCounty && (
          <CountySelect
            counties={counties}
            loading={loadingCounties}
            value={selectedCounty}
            onChange={setSelectedCounty}
          />
        )}

        {errorMessage}

        <div className="stripe-payment-wrapper">
          <StripePayment
            amount={plan.price}
            onSuccess={handlePaymentSuccess}
            onError={handlePaymentError}
          />
        </div>
      </>
    );
  };

  return (
    <div className="plan-page">
      <PageTopbar />

      <main className="plan-main">
        <section className="plan-card">
          <span className={`plan-chip ${alreadyPurchased ? "purchased-chip" : ""}`}>
            {alreadyPurchased ? t("purchased") : t("selectedPlan")}
          </span>
          <h1>{t(plan.titleKey)}</h1>
          <p>{t(plan.descriptionKey)}</p>
          <div className="plan-price">
            <span className="price-amount">{formatPrice(plan.price)}</span>
            {plan.monthly && <span className="price-period">/ {t("monthPeriod")}</span>}
          </div>
        </section>

        <section className="checkout-card">
          <h2>{t("payment")}</h2>

          {renderCheckout()}

          {(alreadyPurchased || blockedByOtherPlan) && errorMessage}

          <div className="plan-actions">
            <button type="button" className="secondary-btn" onClick={() => navigate("/")}>
              {t("backHome")}
            </button>
          </div>
        </section>
      </main>
    </div>
  );
}
