import test from "node:test";
import assert from "node:assert/strict";

import {
  formatValue,
  getFeaturePopupRows,
  getForestRating,
  getLayerName,
  getScoreRating,
  translateForestType,
  translatePlaceName,
} from "./formatters.js";

test("getLayerName maps known layers and falls back", () => {
  assert.equal(getLayerName("coarse"), "Abstraktus rodymas");
  assert.equal(getLayerName("detail"), "Detalus rodymas");
  assert.equal(getLayerName("coarse", "en"), "Abstract view");
  assert.equal(getLayerName("unknown"), "-");
});

test("formatValue formats numbers and missing values", () => {
  assert.equal(formatValue(1.234), "1.23");
  assert.equal(formatValue(null), "-");
  assert.equal(formatValue(undefined), "-");
});

test("rating helpers return expected threshold labels", () => {
  assert.equal(getScoreRating(1), "Labai tinkama");
  assert.equal(getScoreRating(0.8), "Labai tinkama");
  assert.equal(getScoreRating(0.8, "en"), "Highly suitable");
  assert.equal(getScoreRating(0.6), "Tinkama");
  assert.equal(getScoreRating(0.4), "Vidutinė vertė");
  assert.equal(getScoreRating(0.2), "Ribota vertė");
  assert.equal(getScoreRating(0.2, "en"), "Limited potential");
  assert.equal(getScoreRating(0.1), "Netinkama");

  assert.equal(getForestRating(0.9), "Labai daug miško");
  assert.equal(getForestRating(0.9, "en"), "Very high forest coverage");
  assert.equal(getForestRating(0.5), "Vidutiniškai daug miško");
  assert.equal(getForestRating(0), "Labai mažai miško");
});

test("translates known map values for English UI", () => {
  assert.equal(translateForestType("Lapuočių miškai", "en"), "Deciduous forests");
  assert.equal(translatePlaceName("Panevėžio apskritis", "en", "county"), "Panevezys county");
  assert.equal(
    translatePlaceName("Klaipėdos r. sav.", "en", "municipality"),
    "Klaipeda district municipality",
  );
});

test("getFeaturePopupRows formats values and falls back for missing ones", () => {
  const { title, rows } = getFeaturePopupRows({
    layer: "coarse",
    final_score: 0.72,
    forest_pct: 0.456,
    restrictions_index: 0.9,
    soil_index: 0.5,
  });

  assert.equal(title, "Abstraktus rodymas");
  assert.deepEqual(
    rows.map(({ label, value, detail }) => [label, value, detail]),
    [
      ["Miško tipas", "-", undefined],
      ["Savivaldybė", "-", undefined],
      ["Apskritis", "-", undefined],
      ["Investicinis indeksas", "0.72", "Tinkama"],
      ["Miško dalis pateiktame plote", "45.60%", "Vidutiniškai daug miško"],
      ["Miško veiklos ribojimų indeksas", "0.90", "Labai tinkama"],
      ["Dirvožemio indeksas", "0.50", "Vidutinė vertė"],
      ["Kelių indeksas", "-", "-"],
    ],
  );
});

test("getFeaturePopupRows renders English labels and ratings", () => {
  const { title, rows } = getFeaturePopupRows(
    {
      layer: "coarse",
      final_score: 0.72,
      forest_pct: 0.456,
      forest_type: "Spygliuočių miškai",
      municipality: "Vilniaus r. sav.",
      county: "Vilniaus apskritis",
      road_score: 0.3,
    },
    "en",
  );

  assert.equal(title, "Abstract view");
  assert.deepEqual(
    rows.slice(0, 4).map(({ label, value }) => [label, value]),
    [
      ["Forest type", "Coniferous forests"],
      ["Municipality", "Vilnius district municipality"],
      ["County", "Vilnius county"],
      ["Investment index", "0.72"],
    ],
  );
  assert.equal(rows.at(-1).detailLabel, "Accessibility");
  assert.equal(rows.at(-1).detail, "Limited potential");
});
