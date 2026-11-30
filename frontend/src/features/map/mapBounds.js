import { normalizeText } from "../../utils/text.js";

const LITHUANIA_BOUNDS = [
  [53.85, 20.75],
  [56.45, 26.95],
];

// Keys are normalized with normalizeText().
const COUNTY_BOUNDS = {
  "alytaus apskritis": [
    [53.86, 23.45],
    [54.82, 25.25],
  ],
  "kauno apskritis": [
    [54.52, 22.78],
    [55.58, 25.05],
  ],
  "klaipedos apskritis": [
    [55.17, 20.86],
    [56.45, 22.38],
  ],
  "marijampoles apskritis": [
    [54.2, 22.5],
    [55.13, 23.78],
  ],
  "panevezio apskritis": [
    [55.34, 23.45],
    [56.45, 25.6],
  ],
  "siauliu apskritis": [
    [55.55, 22.3],
    [56.48, 24.45],
  ],
  "taurages apskritis": [
    [55.0, 21.55],
    [56.05, 23.35],
  ],
  "telsiu apskritis": [
    [55.65, 21.25],
    [56.45, 22.95],
  ],
  "utenos apskritis": [
    [55.05, 24.55],
    [56.45, 26.85],
  ],
  "vilniaus apskritis": [
    [54.05, 24.35],
    [55.55, 26.95],
  ],
};

export function getMapBounds(county) {
  return COUNTY_BOUNDS[normalizeText(county)] || LITHUANIA_BOUNDS;
}
