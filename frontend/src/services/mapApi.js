import axios from "axios";
import { API } from "../api.js";

export async function fetchGridData({ layer, bbox, weights, county, signal }) {
  const response = await API.get("/grid", {
    params: {
      layer,
      bbox,
      w_restr: weights.restrictions,
      w_soil: weights.soil,
      w_road: weights.road,
      ...(county && { county }),
      // Only the properties that the map shows: a much smaller response.
      compact: true,
    },
    signal,
  });
  return response.data;
}

export function isCancelledRequest(error) {
  return axios.isCancel(error);
}

export async function fetchCounties() {
  const response = await API.get("/counties");
  const items = response.data?.items;
  return Array.isArray(items) ? items : [];
}
