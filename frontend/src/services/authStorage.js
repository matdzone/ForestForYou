import { STORAGE_KEYS } from "./storage.js";

export function getStoredToken() {
  return localStorage.getItem(STORAGE_KEYS.token);
}

export function loadStoredAuth() {
  const token = getStoredToken();
  const rawUser = localStorage.getItem(STORAGE_KEYS.user);

  if (!token || !rawUser) {
    return { token: null, user: null };
  }

  try {
    return { token, user: JSON.parse(rawUser) };
  } catch {
    clearStoredAuth();
    return { token: null, user: null };
  }
}

export function storeAuth(token, user) {
  localStorage.setItem(STORAGE_KEYS.token, token);
  localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(user));
}

export function clearStoredAuth() {
  localStorage.removeItem(STORAGE_KEYS.token);
  localStorage.removeItem(STORAGE_KEYS.user);
}
