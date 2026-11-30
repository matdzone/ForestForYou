// Every localStorage key of the application.
export const STORAGE_KEYS = {
  token: "token",
  user: "user",
  language: "language",
  purchasedCounty: "purchased_county",
};

export function getPurchasedCounty() {
  return localStorage.getItem(STORAGE_KEYS.purchasedCounty);
}

export function storePurchasedCounty(county) {
  localStorage.setItem(STORAGE_KEYS.purchasedCounty, county);
}
