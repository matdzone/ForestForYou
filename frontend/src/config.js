// Undefined outside of Vite, for example in the Node test runner.
const env = import.meta.env ?? {};

export const API_BASE = env.VITE_API_URL || "/api";
export const STRIPE_PUBLISHABLE_KEY = env.VITE_STRIPE_PUBLISHABLE_KEY;
