import { useEffect, useRef } from "react";
import { refreshToken } from "../../services/authApi.js";
import { getStoredToken, storeAuth } from "../../services/authStorage.js";
import { getTokenExpiresAt } from "./tokenExpiry.js";

const IDLE_TIMEOUT_MS = 4 * 60 * 60 * 1000;
const REFRESH_CHECK_MS = 5 * 60 * 1000;
const REFRESH_BEFORE_EXP_MS = 20 * 60 * 1000;
const ACTIVITY_EVENTS = ["click", "keydown", "mousemove", "scroll", "touchstart"];

// Extends the session of an active user shortly before its token expires.
export function useSessionRefresh(onRefreshed) {
  const lastActivityRef = useRef(0);

  useEffect(() => {
    const recordActivity = () => {
      lastActivityRef.current = Date.now();
    };

    recordActivity();

    ACTIVITY_EVENTS.forEach((eventName) => {
      window.addEventListener(eventName, recordActivity, { passive: true });
    });

    return () => {
      ACTIVITY_EVENTS.forEach((eventName) => {
        window.removeEventListener(eventName, recordActivity);
      });
    };
  }, []);

  useEffect(() => {
    const maybeRefreshSession = async () => {
      const expiresAt = getTokenExpiresAt(getStoredToken());
      const isRecentlyActive = Date.now() - lastActivityRef.current < IDLE_TIMEOUT_MS;

      if (!expiresAt || !isRecentlyActive) return;
      if (expiresAt - Date.now() > REFRESH_BEFORE_EXP_MS) return;

      try {
        const { access_token: token, user } = await refreshToken();
        storeAuth(token, user);
        onRefreshed(user);
      } catch (error) {
        console.error("Nepavyko atnaujinti prisijungimo sesijos:", error);
      }
    };

    const interval = setInterval(maybeRefreshSession, REFRESH_CHECK_MS);
    return () => clearInterval(interval);
  }, [onRefreshed]);
}
