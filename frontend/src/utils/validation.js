const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const MIN_PASSWORD_LENGTH = 8;

export function isValidEmail(value) {
  return EMAIL_PATTERN.test(value.trim());
}

// Mirrors validate_password_strength() of the backend, including letters such as "Ą" and "ž".
export function isStrongPassword(value) {
  return (
    [...value].length >= MIN_PASSWORD_LENGTH &&
    /\p{Lu}/u.test(value) &&
    /\p{Nd}/u.test(value) &&
    /[^\p{L}\p{N}]/u.test(value)
  );
}
