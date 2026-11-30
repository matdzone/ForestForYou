import test from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage = { getItem: () => null, removeItem: () => {} };

const { API } = await import("../api.js");
const { fetchCounties, fetchGridData, isCancelledRequest } = await import("./mapApi.js");

const QUERY = {
  layer: "detail",
  bbox: "1,2,3,4",
  weights: { restrictions: 40, soil: 30, road: 30 },
};

function stubAdapter(t, respond) {
  const requests = [];
  const originalAdapter = API.defaults.adapter;
  API.defaults.adapter = async (config) => {
    requests.push(new URL(API.getUri(config), "http://test"));
    return { status: 200, headers: {}, config, data: await respond(config) };
  };
  t.after(() => {
    API.defaults.adapter = originalAdapter;
  });
  return requests;
}

test("fetchGridData builds query params and returns JSON", async (t) => {
  const requests = stubAdapter(t, () => ({ features: [] }));

  const result = await fetchGridData({ ...QUERY, county: "Vilniaus apskritis" });

  assert.deepEqual(result, { features: [] });
  assert.equal(requests[0].pathname, "/api/grid");
  assert.deepEqual(Object.fromEntries(requests[0].searchParams), {
    layer: "detail",
    bbox: "1,2,3,4",
    w_restr: "40",
    w_soil: "30",
    w_road: "30",
    county: "Vilniaus apskritis",
    compact: "true",
  });
});

test("a cancelled request is recognised", async (t) => {
  const requests = stubAdapter(t, () => ({ features: [] }));
  const controller = new AbortController();
  controller.abort();

  await assert.rejects(fetchGridData({ ...QUERY, signal: controller.signal }), (error) =>
    isCancelledRequest(error),
  );
  assert.equal(requests.length, 0);
  assert.equal(isCancelledRequest(new Error("HTTP 500")), false);
});

test("fetchGridData leaves out an empty county", async (t) => {
  const requests = stubAdapter(t, () => ({ features: [] }));

  await fetchGridData({ ...QUERY, county: "" });

  assert.equal(requests[0].searchParams.has("county"), false);
});

test("fetchGridData rejects when the request fails", async (t) => {
  stubAdapter(t, () => {
    throw new Error("HTTP 500");
  });

  await assert.rejects(fetchGridData(QUERY), /HTTP 500/);
});

test("fetchCounties returns a list even for an unexpected response", async (t) => {
  stubAdapter(t, () => ({ items: ["Kauno apskritis"] }));
  assert.deepEqual(await fetchCounties(), ["Kauno apskritis"]);

  stubAdapter(t, () => "unexpected");
  assert.deepEqual(await fetchCounties(), []);
});
