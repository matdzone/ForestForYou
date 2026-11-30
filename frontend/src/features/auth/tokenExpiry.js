// Expiration time of a JWT in milliseconds, null when the token cannot be read.
export function getTokenExpiresAt(token) {
  if (!token) return null;

  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const payload = JSON.parse(atob(base64));
    return payload.exp ? payload.exp * 1000 : null;
  } catch (error) {
    console.error("Nepavyko nuskaityti prisijungimo tokeno:", error);
    return null;
  }
}
