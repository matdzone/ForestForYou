export const WEIGHT_FIELDS = ["restrictions", "soil", "road"];

const MAX_WEIGHT_SUM = 100;

export const DEFAULT_WEIGHTS = {
  restrictions: 40,
  soil: 30,
  road: 30,
};

export function sumWeights(weights) {
  return WEIGHT_FIELDS.reduce((sum, field) => sum + weights[field], 0);
}

// Changes one weight and caps it so that the sum of all weights does not exceed 100.
export function limitWeight(weights, field, rawValue) {
  const value = Math.min(Math.max(Number(rawValue) || 0, 0), MAX_WEIGHT_SUM);
  const otherSum = sumWeights(weights) - weights[field];

  return { ...weights, [field]: Math.max(Math.min(value, MAX_WEIGHT_SUM - otherSum), 0) };
}
