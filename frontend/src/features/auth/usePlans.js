import { useCallback, useState } from "react";
import { getStoredToken } from "../../services/authStorage.js";
import * as planApi from "../../services/planApi.js";

const NO_PLANS = { purchasedPlans: [], activePlan: null, hasActivePlan: false };

function requireToken() {
  if (!getStoredToken()) {
    throw new Error("Prisijunkite ir bandykite dar kartą.");
  }
}

async function loadUserPlans() {
  try {
    const data = await planApi.fetchUserPlans();
    const purchasedPlans = data.purchased_plans || [];
    return { purchasedPlans, activePlan: data.active_plan || purchasedPlans[0] || null };
  } catch (error) {
    console.error("Nepavyko gauti naudotojo planų:", error);
    return { purchasedPlans: [], activePlan: null };
  }
}

async function loadHasActivePlan() {
  try {
    return await planApi.fetchHasActivePlan();
  } catch (error) {
    console.error("Nepavyko patikrinti aktyvaus plano:", error);
    return false;
  }
}

export function usePlans() {
  const [plans, setPlans] = useState(NO_PLANS);

  const refreshPlans = useCallback(async () => {
    if (!getStoredToken()) return;

    const [userPlans, hasActivePlan] = await Promise.all([loadUserPlans(), loadHasActivePlan()]);

    // The session may have ended while the requests were in progress.
    setPlans(getStoredToken() ? { ...userPlans, hasActivePlan } : NO_PLANS);
  }, []);

  const clearPlans = useCallback(() => {
    setPlans(NO_PLANS);
  }, []);

  const recordPurchase = useCallback(
    async (planId, transactionId) => {
      requireToken();

      try {
        const data = await planApi.recordPurchase(planId, transactionId);
        if (data.success) {
          await refreshPlans();
        }
        return data;
      } catch (error) {
        console.error("Nepavyko įrašyti pirkimo:", error);
        throw error;
      }
    },
    [refreshPlans],
  );

  const cancelActivePlan = useCallback(async () => {
    requireToken();

    const data = await planApi.cancelActivePlan();
    await refreshPlans();
    return data;
  }, [refreshPlans]);

  return { ...plans, refreshPlans, clearPlans, recordPurchase, cancelActivePlan };
}
