import axios from "axios";
import { API_BASE } from "./config.js";
import { clearStoredAuth, getStoredToken } from "./services/authStorage.js";

// A 401 from these endpoints is a form error, not an expired session.
const AUTH_FORM_PATHS = ["/login", "/register", "/forgot-password", "/reset-password"];

let unauthorizedHandler = null;

// The handler is called after the stored session has been rejected by the API.
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export const API = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

API.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

API.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url || "";
    const isAuthFormRequest = AUTH_FORM_PATHS.some((path) => requestUrl.includes(path));

    if (error.response?.status === 401 && !isAuthFormRequest && getStoredToken()) {
      clearStoredAuth();
      unauthorizedHandler?.();
    }
    return Promise.reject(error);
  },
);
