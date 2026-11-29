export const PLANS = [
  {
    id: "county_day",
    titleKey: "countyDayTitle",
    descriptionKey: "countyDayDescription",
    price: 14.99,
    needsCounty: true,
  },
  {
    id: "lithuania_day",
    titleKey: "lithuaniaDayTitle",
    descriptionKey: "lithuaniaDayDescription",
    price: 24.99,
  },
  {
    id: "lithuania_month",
    titleKey: "lithuaniaMonthTitle",
    descriptionKey: "lithuaniaMonthDescription",
    price: 39.99,
    monthly: true,
  },
];

const [DEFAULT_PLAN] = PLANS;

export function getPlan(planId) {
  return PLANS.find((plan) => plan.id === planId) || DEFAULT_PLAN;
}

export function formatPrice(price) {
  return `${price.toFixed(2).replace(".", ",")} €`;
}

export function toCents(price) {
  return Math.round(price * 100);
}

export function buildMapPath(county) {
  return county ? `/map?county=${encodeURIComponent(county)}` : "/map";
}
