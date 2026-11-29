import { API } from "../api.js";

export async function fetchGridData({ layer, bbox, weights, county }) {
  const response = await API.get("/grid", {
    params: {
      layer,
      bbox,
      w_restr: weights.restrictions,
      w_soil: weights.soil,
      w_road: weights.road,
      ...(county && { county }),
    },
  });
  return response.data;
}

export async function fetchCounties() {
  const response = await API.get("/counties");
  const items = response.data?.items;
  return Array.isArray(items) ? items : [];
}
