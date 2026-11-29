import test from "node:test";
import assert from "node:assert/strict";

const store = new Map();
globalThis.localStorage = {
  getItem: (key) => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, value),
  removeItem: (key) => store.delete(key),
};

const authApi = await import("./authApi.js");
const planApi = await import("./planApi.js");
const { API, setUnauthorizedHandler } = await import("../api.js");

function stubAdapter(t, respond) {
  const originalAdapter = API.defaults.adapter;
  API.defaults.adapter = async (config) => {
    const { status, data } = respond(config);
    const response = { status, data, headers: {}, config };
    if (status >= 400) {
      throw Object.assign(new Error(`HTTP ${status}`), { config, response });
    }
    return response;
  };
  t.after(() => {
    API.defaults.adapter = originalAdapter;
    setUnauthorizedHandler(null);
    store.clear();
  });
}

test("auth and plan helpers call the expected endpoints", async (t) => {
  const calls = [];
  stubAdapter(t, (config) => {
    calls.push([config.method, config.url, config.data && JSON.parse(config.data)]);
    return { status: 200, data: { has_active_plan: true } };
  });

  await authApi.loginUser({ username: "a" });
  await authApi.registerUser({ email: "a" });
  await authApi.requestPasswordReset("a@example.com");
  await authApi.resetPassword({ token: "t" });
  await authApi.refreshToken();
  await planApi.fetchUserPlans();
  assert.equal(await planApi.fetchHasActivePlan(), true);
  await planApi.recordPurchase("county_day", "tx");
  await planApi.cancelActivePlan();
  await planApi.createPaymentIntent(1499);

  assert.deepEqual(calls, [
    ["post", "/login", { username: "a" }],
    ["post", "/register", { email: "a" }],
    ["post", "/forgot-password", { username: "a@example.com" }],
    ["post", "/reset-password", { token: "t" }],
    ["post", "/refresh-token", {}],
    ["get", "/api/user-plans", undefined],
    ["get", "/api/has-active-plan", undefined],
    ["post", "/api/record-purchase", { plan_id: "county_day", transaction_id: "tx" }],
    ["post", "/api/cancel-active-plan", {}],
    ["post", "/api/create-payment-intent", { amount: 1499, currency: "eur" }],
  ]);
});

test("the stored token is sent with every request", async (t) => {
  let authorization;
  stubAdapter(t, (config) => {
    authorization = config.headers.Authorization;
    return { status: 200, data: {} };
  });
  store.set("token", "jwt");

  await planApi.fetchUserPlans();

  assert.equal(authorization, "Bearer jwt");
});

test("a rejected session is cleared and reported once", async (t) => {
  let reported = 0;
  stubAdapter(t, () => ({ status: 401, data: {} }));
  setUnauthorizedHandler(() => {
    reported += 1;
  });
  store.set("token", "jwt");

  await assert.rejects(planApi.fetchUserPlans());
  await assert.rejects(planApi.fetchUserPlans());

  assert.equal(reported, 1);
  assert.equal(store.has("token"), false);
});

test("wrong credentials do not end the session", async (t) => {
  let reported = 0;
  stubAdapter(t, () => ({ status: 401, data: {} }));
  setUnauthorizedHandler(() => {
    reported += 1;
  });
  store.set("token", "jwt");

  await assert.rejects(authApi.loginUser({ username: "a" }));

  assert.equal(reported, 0);
  assert.equal(store.get("token"), "jwt");
});

test("getAuthErrorMessage prefers backend detail over fallback", () => {
  assert.equal(
    authApi.getAuthErrorMessage({ response: { data: { detail: "Blogai" } } }, "Fallback"),
    "Blogai",
  );
  assert.equal(authApi.getAuthErrorMessage({}, "Fallback"), "Fallback");
});

test("getAuthErrorMessage translates known backend auth details", () => {
  const t = (key) =>
    ({
      authEmailExists: "A user with this email address already exists.",
      strongPassword: "Password rules",
      fieldRequired: "Fill in the fields.",
    })[key] || key;
  const translate = (detail) =>
    authApi.getAuthErrorMessage({ response: { data: { detail } } }, "Fallback", t);

  assert.equal(
    translate("Naudotojas su šiuo el. pašto adresu jau egzistuoja."),
    "A user with this email address already exists.",
  );
  assert.equal(
    translate(
      "Slaptažodis turi būti bent 8 simbolių, turėti bent vieną didžiąją raidę, bent vieną skaičių ir bent vieną specialų simbolį.",
    ),
    "Password rules",
  );
  assert.equal(
    translate([{ msg: "Field required" }, { msg: "Field required" }]),
    "Fill in the fields.",
  );
});
