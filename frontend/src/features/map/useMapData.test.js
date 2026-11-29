import test from "node:test";
import assert from "node:assert/strict";

import { buildRequestKey, buildTopThree, mapBoundsToBbox } from "./useMapData.js";

function feature(id, score, extra = {}) {
  return {
    id,
    geometry: { type: "Point", coordinates: [24, 55] },
    properties: {
      final_score: score,
      layer: "coarse",
      forest_type: extra.forest_type,
      municipality: extra.municipality,
      county: extra.county,
    },
  };
}

test("buildTopThree sorts by score, ranks results, and skips missing scores", () => {
  const features = [
    feature("low", 0.2),
    { id: "missing", properties: {} },
    feature("best", 0.9, {
      forest_type: "Spygliuociu miskai",
      municipality: "Kauno r. sav.",
      county: "Kauno apskritis",
    }),
    feature("third", 0.5),
    feature("second", 0.7),
  ];

  const top3 = buildTopThree(features);

  assert.deepEqual(
    top3.map((item) => item.rank),
    [1, 2, 3],
  );
  assert.deepEqual(
    top3.map((item) => item.score),
    [0.9, 0.7, 0.5],
  );
  assert.equal(top3[0].forestType, "Spygliuociu miskai");
  assert.equal(top3[0].municipality, "Kauno r. sav.");
  assert.equal(top3[0].county, "Kauno apskritis");
  assert.equal(top3[0].feature.id, "best");
});

test("buildTopThree uses display fallbacks for missing labels", () => {
  const [item] = buildTopThree([feature("one", 0.8)]);

  assert.equal(item.forestType, "-");
  assert.equal(item.municipality, "-");
  assert.equal(item.county, "-");
});

test("buildRequestKey includes layer, bbox, weights, and county", () => {
  const key = buildRequestKey(
    "detail",
    "1,2,3,4",
    { restrictions: 40, soil: 30, road: 30 },
    "Kauno apskritis",
  );

  assert.equal(key, "detail|1,2,3,4|40|30|30|Kauno apskritis");
});

test("mapBoundsToBbox converts leaflet bounds from EPSG:4326 to EPSG:3346", () => {
  const bbox = mapBoundsToBbox({
    getBounds() {
      return {
        getSouthWest: () => ({ lng: 24, lat: 55 }),
        getNorthEast: () => ({ lng: 25, lat: 56 }),
      };
    },
  });

  const parts = bbox.split(",").map(Number);

  assert.equal(parts.length, 4);
  assert.ok(parts.every(Number.isFinite));
  assert.ok(parts[0] < parts[2]);
  assert.ok(parts[1] < parts[3]);
});
