import { API } from "../api.js";

export async function fetchUserPlans() {
  const response = await API.get("/api/user-plans");
  return response.data;
}

export async function fetchHasActivePlan() {
  const response = await API.get("/api/has-active-plan");
  return response.data.has_active_plan || false;
}

export async function recordPurchase(planId, transactionId) {
  const response = await API.post("/api/record-purchase", {
    plan_id: planId,
    transaction_id: transactionId,
  });
  return response.data;
}

export async function cancelActivePlan() {
  const response = await API.post("/api/cancel-active-plan", {});
  return response.data;
}

// The amount is in cents.
export async function createPaymentIntent(amount) {
  const response = await API.post("/api/create-payment-intent", { amount, currency: "eur" });
  return response.data;
}
