import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import FormField from "../components/FormField";
import FormMessages from "../components/FormMessages";
import { useLanguage } from "../context/LanguageContext";
import { getAuthErrorMessage, registerUser, translateAuthMessage } from "../services/authApi";
import { isStrongPassword, isValidEmail } from "../utils/validation";

const REDIRECT_DELAY_MS = 800;

const EMPTY_FORM = {
  firstName: "",
  lastName: "",
  email: "",
  password: "",
  confirmPassword: "",
};

export default function Register() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const setField = (field) => (value) => setForm((current) => ({ ...current, [field]: value }));

  const validateForm = () => {
    if (!form.firstName.trim()) return t("firstNameRequired");
    if (!form.lastName.trim()) return t("lastNameRequired");
    if (!isValidEmail(form.email)) return t("invalidEmail");
    if (!isStrongPassword(form.password)) return t("strongPassword");
    if (form.password !== form.confirmPassword) return t("passwordsDoNotMatch");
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
      const response = await registerUser({
        first_name: form.firstName.trim(),
        last_name: form.lastName.trim(),
        email: form.email.trim(),
        password: form.password,
      });
      setFormSuccess(translateAuthMessage(response.message, t) || t("accountCreated"));
      setForm(EMPTY_FORM);
      window.setTimeout(() => navigate("/login"), REDIRECT_DELAY_MS);
    } catch (error) {
      setFormError(getAuthErrorMessage(error, t("genericError"), t));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout variant="register" title={t("registerTitle")} intro={t("registerIntro")}>
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <FormField
          label={t("firstName")}
          type="text"
          autoComplete="given-name"
          value={form.firstName}
          onChange={setField("firstName")}
          placeholder={t("firstName")}
        />
        <FormField
          label={t("lastName")}
          type="text"
          autoComplete="family-name"
          value={form.lastName}
          onChange={setField("lastName")}
          placeholder={t("lastName")}
        />
        <FormField
          label={t("email")}
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={setField("email")}
          placeholder={t("emailPlaceholder")}
        />
        <FormField
          label={t("password")}
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={setField("password")}
          placeholder={t("password")}
        />
        <FormField
          label={t("confirmPassword")}
          type="password"
          autoComplete="new-password"
          value={form.confirmPassword}
          onChange={setField("confirmPassword")}
          placeholder={t("confirmPassword")}
        />

        <div className="password-hint">{t("strongPassword")}</div>

        <FormMessages error={formError} success={formSuccess} />

        <button type="submit" className="primary-btn" disabled={submitting}>
          {submitting ? t("processing") : t("createAccount")}
        </button>
      </form>

      <div className="auth-actions">
        <p>{t("alreadyHaveAccount")}</p>
        <NavLink to="/login" className="secondary-btn">
          {t("login")}
        </NavLink>
      </div>
    </AuthLayout>
  );
}
