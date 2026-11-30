import { useState } from "react";
import { loadStripe } from "@stripe/stripe-js";
import { Elements, CardElement, useStripe, useElements } from "@stripe/react-stripe-js";
import { STRIPE_PUBLISHABLE_KEY } from "../config";
import { useLanguage } from "../context/LanguageContext";
import { formatPrice, toCents } from "../features/plans/plans";
import { createPaymentIntent } from "../services/planApi";

const stripePromise = STRIPE_PUBLISHABLE_KEY ? loadStripe(STRIPE_PUBLISHABLE_KEY) : null;

const CARD_ELEMENT_OPTIONS = {
  style: {
    base: {
      fontSize: "16px",
      color: "#424770",
      "::placeholder": {
        color: "#aab7c4",
      },
    },
    invalid: {
      color: "#9e2146",
    },
  },
  hidePostalCode: true,
};

function CheckoutForm({ amount, onSuccess, onError }) {
  const stripe = useStripe();
  const elements = useElements();
  const { t } = useLanguage();
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  const handleFailure = (error) => {
    setErrorMessage(t("paymentFailed"));
    onError?.(error);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!stripe || !elements) {
      setErrorMessage(t("paymentSystemLoading"));
      return;
    }

    setLoading(true);
    setErrorMessage(null);

    try {
      const { clientSecret } = await createPaymentIntent(toCents(amount));

      const { error, paymentIntent } = await stripe.confirmCardPayment(clientSecret, {
        payment_method: {
          card: elements.getElement(CardElement),
        },
      });

      if (error) {
        handleFailure(error);
      } else if (paymentIntent?.status === "succeeded") {
        onSuccess?.(paymentIntent);
      }
    } catch (error) {
      handleFailure(error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <div className="stripe-card-element">
        <CardElement options={CARD_ELEMENT_OPTIONS} />
      </div>

      {errorMessage && (
        <div className="stripe-error-message" role="alert">
          {errorMessage}
        </div>
      )}

      <div className="stripe-button-wrapper">
        <button type="submit" disabled={!stripe || loading} className="stripe-pay-btn">
          {loading ? t("processing") : `${t("pay")} ${formatPrice(amount)}`}
        </button>
      </div>
    </form>
  );
}

export default function StripePayment({ amount, onSuccess, onError }) {
  const { t, language } = useLanguage();

  if (!stripePromise) {
    return <div className="stripe-error-container">{t("stripeMissing")}</div>;
  }

  return (
    <Elements
      key={language}
      stripe={stripePromise}
      options={{ locale: language === "en" ? "en" : "lt" }}
    >
      <CheckoutForm amount={amount} onSuccess={onSuccess} onError={onError} />
    </Elements>
  );
}
