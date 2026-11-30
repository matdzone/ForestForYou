import { getTranslations, translate } from "../../i18n/index.js";
import { COUNTY_TRANSLATIONS, PLACE_BASE_TRANSLATIONS } from "../../i18n/placeNames.js";
import { normalizeText } from "../../utils/text.js";
import { getScoreClass, SCORE_CLASSES } from "./scoreClasses.js";

function getMapCopy(language) {
  return getTranslations(language).map;
}

function translateMunicipality(value, language) {
  if (language !== "en" || !value) return value || "-";

  const normalized = normalizeText(value);
  const districtMatch = normalized.match(/^(.+?)\s+r\.\s+sav\.$/);
  const cityMatch = normalized.match(/^(.+?)\s+m\.\s+sav\.$/);
  const municipalityMatch = normalized.match(/^(.+?)\s+sav\.$/);
  const base = districtMatch?.[1] || cityMatch?.[1] || municipalityMatch?.[1];

  if (!base) return value;

  const translatedBase =
    PLACE_BASE_TRANSLATIONS[base] || value.replace(/\s+(r\.|m\.)?\s*sav\.$/i, "");
  if (districtMatch) return `${translatedBase} district municipality`;
  if (cityMatch) return `${translatedBase} city municipality`;
  return `${translatedBase} municipality`;
}

export function translatePlaceName(value, language = "lt", type = "generic") {
  if (!value) return "-";
  if (language !== "en") return value;

  const normalized = normalizeText(value);
  if (type === "county" || normalized.endsWith("apskritis")) {
    return COUNTY_TRANSLATIONS[normalized] || value.replace(/\s+apskritis$/i, " county");
  }

  if (type === "municipality" || normalized.endsWith("sav.")) {
    return translateMunicipality(value, language);
  }

  return value;
}

export function translateForestType(value, language = "lt") {
  if (!value) return "-";
  return getMapCopy(language).forestTypes[normalizeText(value)] || value;
}

export function getLayerName(layer, language = "lt") {
  return getMapCopy(language).layers[layer] || "-";
}

export function formatValue(value) {
  return value != null ? Number(value).toFixed(2) : "-";
}

export function getScoreRating(value, language = "lt") {
  return translate(language, getScoreClass(value).labelKey);
}

export function getForestRating(value, language = "lt") {
  const classIndex = SCORE_CLASSES.indexOf(getScoreClass(value));
  return getMapCopy(language).forestRatings.at(-1 - classIndex);
}

export function getFeaturePopupRows(properties = {}, language = "lt") {
  const finalScore = properties.final_score ?? null;
  const forest = properties.forest_pct ?? null;
  const restrictions = properties.restrictions_index ?? null;
  const soil = properties.soil_index ?? null;
  const road = properties.road_score ?? null;
  const { fields } = getMapCopy(language);
  const rateScore = (value) => (value != null ? getScoreRating(value, language) : "-");

  return {
    title: getLayerName(properties.layer, language),
    rows: [
      {
        label: fields.forestType,
        value: translateForestType(properties.forest_type, language),
        spacing: "after",
      },
      {
        label: fields.municipality,
        value: translatePlaceName(properties.municipality, language, "municipality"),
      },
      {
        label: fields.county,
        value: translatePlaceName(properties.county, language, "county"),
        spacing: "after",
      },
      {
        label: fields.finalScore,
        value: formatValue(finalScore),
        detail: rateScore(finalScore),
        spacing: "after",
      },
      {
        label: fields.forestShare,
        value: forest != null ? `${(forest * 100).toFixed(2)}%` : "-",
        detail: forest != null ? getForestRating(forest, language) : "-",
        spacing: "after",
      },
      {
        label: fields.restrictions,
        value: formatValue(restrictions),
        detail: rateScore(restrictions),
        spacing: "after",
      },
      {
        label: fields.soil,
        value: formatValue(soil),
        detailLabel: fields.soilIndicators,
        detail: rateScore(soil),
        spacing: "after",
      },
      {
        label: fields.road,
        value: formatValue(road),
        detailLabel: fields.accessibility,
        detail: rateScore(road),
      },
    ],
  };
}
