import { useState } from "react";
import { NavLink } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import FormField from "../components/FormField";
import FormMessages from "../components/FormMessages";
import { useLanguage } from "../context/LanguageContext";
import { getAuthErrorMessage, requestPasswordReset } from "../services/authApi";
import { isValidEmail } from "../utils/validation";

export default function ResetPassword() {
  const { t } = useLanguage();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setMessage("");
    setError("");

    if (!isValidEmail(email)) {
      setError(t("invalidEmail"));
      return;
    }

    setSubmitting(true);

    try {
      await requestPasswordReset(email.trim());
      setMessage(t("resetPasswordSent"));
    } catch (requestError) {
      setError(getAuthErrorMessage(requestError, t("genericError"), t));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout title={t("resetPasswordTitle")} intro={t("resetPasswordIntro")}>
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <FormField
          label={t("email")}
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
          placeholder={t("emailPlaceholder")}
        />

        <FormMessages error={error} success={message} />

        <button type="submit" className="primary-btn" disabled={submitting}>
          {submitting ? t("processing") : t("sendResetLink")}
        </button>
      </form>

      <div className="auth-actions">
        <NavLink to="/login" className="secondary-btn">
          {t("backToLogin")}
        </NavLink>
      </div>
    </AuthLayout>
  );
}
