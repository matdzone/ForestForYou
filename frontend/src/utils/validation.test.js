import test from "node:test";
import assert from "node:assert/strict";

import { getTokenExpiresAt } from "../features/auth/tokenExpiry.js";
import { buildMapPath, formatPrice, getPlan, PLANS, toCents } from "../features/plans/plans.js";
import en from "../i18n/en.js";
import { translate } from "../i18n/index.js";
import lt from "../i18n/lt.js";
import { normalizeText } from "./text.js";
import { isStrongPassword, isValidEmail } from "./validation.js";

function shape(value) {
  return value && typeof value === "object"
    ? Object.fromEntries(Object.entries(value).map(([key, item]) => [key, shape(item)]))
    : typeof value;
}

test("email validation ignores surrounding whitespace", () => {
  assert.equal(isValidEmail(" a@example.com "), true);
  assert.equal(isValidEmail("a@example"), false);
  assert.equal(isValidEmail("a b@example.com"), false);
});

test("password rules match the backend, including Lithuanian letters", () => {
  assert.equal(isStrongPassword("Secret1!"), true);
  assert.equal(isStrongPassword("Ąžuolas1!"), true);
  assert.equal(isStrongPassword("Slaptažodi1"), false, "ž is not a special character");
  assert.equal(isStrongPassword("secret1!"), false);
  assert.equal(isStrongPassword("Secrets!"), false);
  assert.equal(isStrongPassword("Secre1!"), false);
});

test("normalizeText removes diacritics", () => {
  assert.equal(normalizeText(" Šiaulių Apskritis "), "siauliu apskritis");
  assert.equal(normalizeText(null), "");
});

test("both languages have the same translation keys", () => {
  assert.deepEqual(shape(en), shape(lt));
});

test("translate falls back to Lithuanian and then to the key", () => {
  assert.equal(translate("en", "login"), "Log in");
  assert.equal(translate("xx", "login"), "Prisijungti");
  assert.equal(translate("en", "missingKey"), "missingKey");
});

test("every plan has its texts and price", () => {
  for (const plan of PLANS) {
    assert.ok(lt[plan.titleKey] && lt[plan.descriptionKey], plan.id);
    assert.equal(toCents(plan.price) / 100, plan.price);
  }
  assert.deepEqual(
    PLANS.map(({ id, price }) => [id, formatPrice(price), toCents(price)]),
    [
      ["county_day", "14,99 €", 1499],
      ["lithuania_day", "24,99 €", 2499],
      ["lithuania_month", "39,99 €", 3999],
    ],
  );
});

test("an unknown plan falls back to a plan that can be bought", () => {
  assert.equal(getPlan("lithuania_day").id, "lithuania_day");
  assert.equal(getPlan("unknown").id, "county_day");
  assert.equal(getPlan(null).id, "county_day");
});

test("buildMapPath encodes the county", () => {
  assert.equal(buildMapPath(null), "/map");
  assert.equal(buildMapPath("Kauno apskritis"), "/map?county=Kauno%20apskritis");
});

test("getTokenExpiresAt reads base64url tokens", () => {
  const base64 = btoa(JSON.stringify({ sub: "~~~???>>>", exp: 100 }));
  const payload = base64.replaceAll("+", "-").replaceAll("/", "_");

  assert.notEqual(payload, base64);

  assert.equal(getTokenExpiresAt(`header.${payload}.signature`), 100_000);
  assert.equal(getTokenExpiresAt(null), null);
});

test("getTokenExpiresAt ignores an unreadable token", (t) => {
  t.mock.method(console, "error", () => {});

  assert.equal(getTokenExpiresAt("broken"), null);
});
