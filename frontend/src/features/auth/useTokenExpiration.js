import { useEffect } from "react";
import { getStoredToken } from "../../services/authStorage.js";
import { getTokenExpiresAt } from "./tokenExpiry.js";

const EXPIRATION_CHECK_MS = 60 * 1000;

export function useTokenExpiration(onExpired) {
  useEffect(() => {
    const checkTokenExpiration = () => {
      const expiresAt = getTokenExpiresAt(getStoredToken());

      if (expiresAt && Date.now() >= expiresAt) {
        onExpired();
      }
    };

    checkTokenExpiration();

    const interval = setInterval(checkTokenExpiration, EXPIRATION_CHECK_MS);
    return () => clearInterval(interval);
  }, [onExpired]);
}
