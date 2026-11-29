import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import FormField from "../components/FormField";
import FormMessages from "../components/FormMessages";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { getAuthErrorMessage, loginUser } from "../services/authApi";
import { isValidEmail } from "../utils/validation";

export default function Login() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const { t } = useLanguage();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const validateForm = () => {
    if (!isValidEmail(email)) return t("invalidEmail");
    if (!password) return t("passwordRequired");
    return "";
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setFormSuccess("");

    const validationError = validateForm();
    setFormError(validationError);
    if (validationError) return;

    setSubmitting(true);

    try {
      const response = await loginUser({ username: email.trim(), password });
      await login(response.access_token, response.user);
      setFormSuccess(t("loginSuccess"));
      navigate("/");
    } catch (error) {
      setFormError(getAuthErrorMessage(error, t("genericError"), t));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout variant="login" title={t("loginTitle")} intro={t("loginIntro")}>
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <FormField
          label={t("email")}
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
          placeholder={t("emailPlaceholder")}
        />
        <FormField
          label={t("password")}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
          placeholder={t("password")}
        />

        <FormMessages error={formError} success={formSuccess} />

        <button type="submit" className="primary-btn" disabled={submitting}>
          {submitting ? t("processing") : t("login")}
        </button>
      </form>

      <div className="auth-actions">
        <NavLink to="/reset-password" className="secondary-btn">
          {t("forgotPassword")}
        </NavLink>
        <NavLink to="/register" className="secondary-btn">
          {t("newAccount")}
        </NavLink>
      </div>
    </AuthLayout>
  );
}
