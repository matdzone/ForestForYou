import { LITHUANIA_BOUNDARY_GEOJSON } from "./lithuaniaBoundary.js";

const WORLD_RING = [
  [-90, -180],
  [-90, 180],
  [90, 180],
  [90, -180],
];

// Rings of a GeoJSON polygon in the [lat, lng] order that Leaflet expects.
export function toLatLngRings({ type, coordinates }) {
  const polygons = type === "MultiPolygon" ? coordinates : [coordinates];
  return polygons.flatMap((polygon) => polygon.map((ring) => ring.map(([lng, lat]) => [lat, lng])));
}

// Covers the whole world except Lithuania.
export const LITHUANIA_MASK_RINGS = [
  WORLD_RING,
  ...toLatLngRings(LITHUANIA_BOUNDARY_GEOJSON.geometry),
];
