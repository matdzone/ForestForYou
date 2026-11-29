import { useCallback, useState } from "react";
import { DEFAULT_WEIGHTS, limitWeight } from "./weights.js";

function toInputs(weights) {
  return Object.fromEntries(
    Object.entries(weights).map(([field, value]) => [field, String(value)]),
  );
}

// The number inputs keep their own text so that a field can be empty while it is being edited.
export function useWeights() {
  const [state, setState] = useState({
    weights: DEFAULT_WEIGHTS,
    inputs: toInputs(DEFAULT_WEIGHTS),
  });

  const setWeight = useCallback((field, rawValue) => {
    setState(({ weights, inputs }) => {
      const nextWeights = limitWeight(weights, field, rawValue);
      return {
        weights: nextWeights,
        inputs: { ...inputs, [field]: String(nextWeights[field]) },
      };
    });
  }, []);

  const changeInput = useCallback(
    (field, rawValue) => {
      if (!/^\d{0,3}$/.test(rawValue)) return;

      if (rawValue !== "") {
        setWeight(field, rawValue);
        return;
      }

      setState(({ weights, inputs }) => ({ weights, inputs: { ...inputs, [field]: "" } }));
    },
    [setWeight],
  );

  const blurInput = useCallback((field) => {
    setState(({ weights, inputs }) => {
      const nextWeights = inputs[field] === "" ? limitWeight(weights, field, 0) : weights;
      return {
        weights: nextWeights,
        inputs: { ...inputs, [field]: String(nextWeights[field]) },
      };
    });
  }, []);

  return { weights: state.weights, weightInputs: state.inputs, setWeight, changeInput, blurInput };
}
