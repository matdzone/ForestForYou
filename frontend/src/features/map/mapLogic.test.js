import test from "node:test";
import assert from "node:assert/strict";

import { LITHUANIA_MASK_RINGS, toLatLngRings } from "./lithuaniaMask.js";
import { getMapBounds } from "./mapBounds.js";
import { getFeatureStyle, getPopupId } from "./mapFeatures.js";
import { formatScoreRange, getScoreClass, SCORE_CLASSES } from "./scoreClasses.js";
import { DEFAULT_WEIGHTS, limitWeight, sumWeights } from "./weights.js";

test("score classes cover the whole range without gaps", () => {
  assert.equal(SCORE_CLASSES[0].max, 1);
  assert.equal(SCORE_CLASSES.at(-1).min, 0);
  SCORE_CLASSES.slice(1).forEach((scoreClass, index) => {
    assert.equal(scoreClass.max, SCORE_CLASSES[index].min);
  });
  assert.deepEqual(SCORE_CLASSES.map(formatScoreRange), [
    "0.8-1.0",
    "0.6-0.8",
    "0.4-0.6",
    "0.2-0.4",
    "0.0-0.2",
  ]);
});

test("the lower threshold belongs to the class", () => {
  assert.equal(getScoreClass(0.8).labelKey, "excellent");
  assert.equal(getScoreClass(0.7999).labelKey, "good");
  assert.equal(getScoreClass(0).labelKey, "veryBad");
  assert.equal(getScoreClass(-1).labelKey, "veryBad");
});

test("cells use the color of their score class", () => {
  const feature = { properties: { final_score: 0.8 } };

  assert.equal(getFeatureStyle(feature).fillColor, SCORE_CLASSES[0].color);
  assert.equal(getFeatureStyle({}).fillColor, SCORE_CLASSES.at(-1).color);
});

test("selection has priority over hover", () => {
  const feature = { properties: { final_score: 0.5 } };
  const getWeight = (options) => getFeatureStyle(feature, options).weight;

  assert.equal(getWeight(), 0.3);
  assert.equal(getWeight({ isHovered: true }), 2);
  assert.equal(getWeight({ isHovered: true, isSelected: true }), 3);
  assert.equal(getWeight({ isSelected: true, isMobile: true }), 6);
});

test("popup id falls back to the properties of a cell without an id", () => {
  assert.equal(getPopupId({ id: 5 }), "5");
  assert.equal(getPopupId({ properties: { layer: "coarse", county: "A" } }), "coarse||A||");
});

test("county bounds are found with and without diacritics", () => {
  const expected = [
    [55.55, 22.3],
    [56.48, 24.45],
  ];

  assert.deepEqual(getMapBounds("Šiaulių apskritis"), expected);
  assert.deepEqual(getMapBounds(" siauliu apskritis "), expected);
  assert.deepEqual(getMapBounds(""), getMapBounds("unknown"));
});

test("weights are capped so that their sum does not exceed 100", () => {
  assert.deepEqual(limitWeight(DEFAULT_WEIGHTS, "soil", "90"), DEFAULT_WEIGHTS);
  assert.equal(limitWeight(DEFAULT_WEIGHTS, "soil", "10").soil, 10);
  assert.equal(limitWeight(DEFAULT_WEIGHTS, "soil", "-5").soil, 0);
  assert.equal(limitWeight(DEFAULT_WEIGHTS, "soil", "abc").soil, 0);
  assert.equal(limitWeight({ restrictions: 0, soil: 0, road: 0 }, "road", 500).road, 100);
  assert.equal(sumWeights(DEFAULT_WEIGHTS), 100);
});

test("mask rings contain the world and the swapped boundary coordinates", () => {
  const ring = [
    [21, 55],
    [22, 56],
  ];
  const swapped = [
    [55, 21],
    [56, 22],
  ];

  assert.deepEqual(toLatLngRings({ type: "Polygon", coordinates: [ring] }), [swapped]);
  assert.deepEqual(toLatLngRings({ type: "MultiPolygon", coordinates: [[ring], [ring]] }), [
    swapped,
    swapped,
  ]);
  assert.equal(LITHUANIA_MASK_RINGS[0].length, 4);
  assert.ok(LITHUANIA_MASK_RINGS.length > 1);
});
