import { useState } from "react";
import { NavLink, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import FormField from "../components/FormField";
import FormMessages from "../components/FormMessages";
import { useLanguage } from "../context/LanguageContext";
import { getAuthErrorMessage, resetPassword } from "../services/authApi";
import { isStrongPassword } from "../utils/validation";

const REDIRECT_DELAY_MS = 900;

// Some email clients move the query of the link after the hash.
function useResetToken() {
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const hashQuery = location.hash.split("?")[1];

  return searchParams.get("token") || new URLSearchParams(hashQuery).get("token");
}

export default function ResetPasswordConfirm() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const token = useResetToken();
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");

    if (!isStrongPassword(newPassword)) {
      setError(t("strongPassword"));
      return;
    }

    if (newPassword !== confirmPassword) {
      setError(t("passwordsDoNotMatch"));
      return;
    }

    setSubmitting(true);

    try {
      await resetPassword({ token, new_password: newPassword });
      setMessage(t("passwordChanged"));
      window.setTimeout(() => navigate("/login"), REDIRECT_DELAY_MS);
    } catch (requestError) {
      setError(getAuthErrorMessage(requestError, t("expiredCodeGeneric"), t));
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <AuthLayout title={t("errorTitle")} intro={t("resetTokenInvalidLong")}>
        <NavLink to="/reset-password" className="primary-btn">
          {t("tryAgain")}
        </NavLink>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title={t("newPasswordTitle")} intro={t("newPasswordIntro")}>
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <FormField
          label={t("newPassword")}
          type="password"
          autoComplete="new-password"
          value={newPassword}
          onChange={setNewPassword}
          placeholder={t("newPassword")}
        />
        <FormField
          label={t("repeatNewPassword")}
          type="password"
          autoComplete="new-password"
          value={confirmPassword}
          onChange={setConfirmPassword}
          placeholder={t("repeatPassword")}
        />

        <div className="password-hint">{t("strongPassword")}</div>

        <FormMessages error={error} success={message} />

        <button type="submit" className="primary-btn" disabled={submitting}>
          {submitting ? t("processing") : t("changePassword")}
        </button>
      </form>
    </AuthLayout>
  );
}
