/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useNavigate } from "react-router-dom";
import { setUnauthorizedHandler } from "../api";
import { usePlans } from "../features/auth/usePlans";
import { useSessionRefresh } from "../features/auth/useSessionRefresh";
import { useTokenExpiration } from "../features/auth/useTokenExpiration";
import { clearStoredAuth, loadStoredAuth, storeAuth } from "../services/authStorage";

const AuthContext = createContext();

export function useAuth() {
  return useContext(AuthContext);
}

export function AuthProvider({ children }) {
  const navigate = useNavigate();
  const navigateRef = useRef(navigate);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const {
    purchasedPlans,
    activePlan,
    hasActivePlan,
    refreshPlans,
    clearPlans,
    recordPurchase,
    cancelActivePlan,
  } = usePlans();

  useEffect(() => {
    navigateRef.current = navigate;
  }, [navigate]);

  const login = useCallback(
    async (token, userData) => {
      storeAuth(token, userData);
      setUser(userData);

      await refreshPlans();
    },
    [refreshPlans],
  );

  const logout = useCallback(() => {
    clearStoredAuth();
    setUser(null);
    clearPlans();
  }, [clearPlans]);

  const endSession = useCallback(() => {
    logout();
    navigateRef.current("/login");
  }, [logout]);

  useEffect(() => {
    setUnauthorizedHandler(endSession);
    return () => setUnauthorizedHandler(null);
  }, [endSession]);

  useEffect(() => {
    const loadUserData = async () => {
      setLoading(true);
      const { token, user: storedUser } = loadStoredAuth();

      if (token && storedUser) {
        setUser(storedUser);
        await refreshPlans();
      }

      setLoading(false);
    };

    loadUserData();
  }, [refreshPlans]);

  useTokenExpiration(endSession);
  useSessionRefresh(setUser);

  const value = useMemo(
    () => ({
      user,
      login,
      logout,
      purchasedPlans,
      activePlan,
      hasActivePlan,
      isPlanPurchased: (planId) => purchasedPlans.includes(planId),
      recordPurchase,
      cancelActivePlan,
      isAuthenticated: !!user,
      loading,
    }),
    [
      user,
      login,
      logout,
      purchasedPlans,
      activePlan,
      hasActivePlan,
      recordPurchase,
      cancelActivePlan,
      loading,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
