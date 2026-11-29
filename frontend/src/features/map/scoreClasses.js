// Score classes from the best to the worst: the only source of thresholds, colors and labels.
export const SCORE_CLASSES = [
  { min: 0.8, max: 1, color: "#245a43", labelKey: "excellent" },
  { min: 0.6, max: 0.8, color: "#5d9d78", labelKey: "good" },
  { min: 0.4, max: 0.6, color: "#d8b94c", labelKey: "average" },
  { min: 0.2, max: 0.4, color: "#cf8646", labelKey: "bad" },
  { min: 0, max: 0.2, color: "#b85454", labelKey: "veryBad" },
];

export function getScoreClass(score) {
  return SCORE_CLASSES.find(({ min }) => score >= min) || SCORE_CLASSES.at(-1);
}

export function formatScoreRange({ min, max }) {
  return `${min.toFixed(1)}-${max.toFixed(1)}`;
}
