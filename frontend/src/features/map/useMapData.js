import { useCallback, useEffect, useRef, useState } from "react";
import proj4 from "proj4";
import { fetchGridData, isCancelledRequest } from "../../services/mapApi.js";

// Short enough to feel immediate, long enough to skip the intermediate steps of a zoom animation.
const FETCH_DEBOUNCE_MS = 250;
const DETAIL_MIN_ZOOM = 10;
const TOP_COUNT = 3;

proj4.defs("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs");
proj4.defs(
  "EPSG:3346",
  "+proj=tmerc +lat_0=0 +lon_0=24 +k=0.9998 +x_0=500000 +y_0=0 +ellps=GRS80 +units=m +no_defs",
);

export function buildTopThree(features) {
  return [...features]
    .filter((feature) => feature.properties?.final_score != null)
    .sort((a, b) => b.properties.final_score - a.properties.final_score)
    .slice(0, TOP_COUNT)
    .map((feature, index) => ({
      rank: index + 1,
      score: feature.properties.final_score,
      forestType: feature.properties.forest_type || "-",
      municipality: feature.properties.municipality || "-",
      county: feature.properties.county || "-",
      feature,
    }));
}

export function buildRequestKey(preferredLayer, bbox, weights, county) {
  return [preferredLayer, bbox, weights.restrictions, weights.soil, weights.road, county].join("|");
}

export function mapBoundsToBbox(map) {
  const bounds = map.getBounds();
  const sw = bounds.getSouthWest();
  const ne = bounds.getNorthEast();
  const [minx, miny] = proj4("EPSG:4326", "EPSG:3346", [sw.lng, sw.lat]);
  const [maxx, maxy] = proj4("EPSG:4326", "EPSG:3346", [ne.lng, ne.lat]);
  return `${minx},${miny},${maxx},${maxy}`;
}

export function bboxContains(outer, inner) {
  const [ominx, ominy, omaxx, omaxy] = outer.split(",").map(Number);
  const [iminx, iminy, imaxx, imaxy] = inner.split(",").map(Number);
  return iminx >= ominx && iminy >= ominy && imaxx <= omaxx && imaxy <= omaxy;
}

// [minLng, minLat, maxLng, maxLat] of a polygon or multipolygon feature.
export function featureBounds(feature) {
  let minLng = Infinity;
  let minLat = Infinity;
  let maxLng = -Infinity;
  let maxLat = -Infinity;

  const visit = (coordinates) => {
    if (typeof coordinates[0] === "number") {
      const [lng, lat] = coordinates;
      minLng = Math.min(minLng, lng);
      minLat = Math.min(minLat, lat);
      maxLng = Math.max(maxLng, lng);
      maxLat = Math.max(maxLat, lat);
      return;
    }
    coordinates.forEach(visit);
  };

  visit(feature.geometry?.coordinates || []);
  return [minLng, minLat, maxLng, maxLat];
}

// Features that are at least partly inside the [minLng, minLat, maxLng, maxLat] view.
export function featuresInView(features, boundsList, view) {
  const [minLng, minLat, maxLng, maxLat] = view;
  return features.filter((_, index) => {
    const [fMinLng, fMinLat, fMaxLng, fMaxLat] = boundsList[index];
    return fMaxLng >= minLng && fMinLng <= maxLng && fMaxLat >= minLat && fMinLat <= maxLat;
  });
}

function mapView(map) {
  const bounds = map.getBounds();
  return [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];
}

async function fetchLayer(preferredLayer, query) {
  const data = await fetchGridData({ layer: preferredLayer, ...query });

  // Detailed cells may be missing for a part of the map.
  if (preferredLayer === "detail" && !data.features?.length) {
    return { layer: "coarse", data: await fetchGridData({ layer: "coarse", ...query }) };
  }

  return { layer: preferredLayer, data };
}

const NO_CELLS = { featureCount: 0, top3: [] };

export function useMapData(weights, selectedCounty) {
  const [geoData, setGeoData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [currentLayer, setCurrentLayer] = useState("coarse");
  const [dataVersion, setDataVersion] = useState(0);
  const [visibleCells, setVisibleCells] = useState(NO_CELLS);
  const debounceRef = useRef(null);
  const lastRequestKeyRef = useRef("");
  const requestIdRef = useRef(0);
  const abortRef = useRef(null);
  const loadedRef = useRef(null);
  const mapRef = useRef(null);

  const cancelRequest = useCallback(() => {
    requestIdRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
  }, []);

  // Zooming in shows a part of the cells that are already loaded: only the summary changes.
  const showLoadedCells = useCallback((map) => {
    const { features, boundsList } = loadedRef.current;
    const visible = featuresInView(features, boundsList, mapView(map));
    setVisibleCells({ featureCount: visible.length, top3: buildTopThree(visible) });
  }, []);

  const fetchMapData = useCallback(
    async (map) => {
      const preferredLayer = map.getZoom() >= DETAIL_MIN_ZOOM ? "detail" : "coarse";
      const bbox = mapBoundsToBbox(map);
      const requestKey = buildRequestKey(preferredLayer, bbox, weights, selectedCounty);
      const dataKey = buildRequestKey(preferredLayer, "", weights, selectedCounty);

      if (requestKey === lastRequestKeyRef.current) {
        return;
      }
      lastRequestKeyRef.current = requestKey;

      const loaded = loadedRef.current;
      if (loaded?.dataKey === dataKey && bboxContains(loaded.bbox, bbox)) {
        cancelRequest();
        setLoading(false);
        showLoadedCells(map);
        return;
      }

      cancelRequest();
      const requestId = requestIdRef.current;
      const controller = new AbortController();
      abortRef.current = controller;
      setLoading(true);

      try {
        const { layer, data } = await fetchLayer(preferredLayer, {
          bbox,
          weights,
          county: selectedCounty,
          signal: controller.signal,
        });

        if (requestId !== requestIdRef.current) return;

        const features = data?.features || [];
        loadedRef.current = {
          dataKey,
          bbox,
          features,
          boundsList: features.map(featureBounds),
        };
        setGeoData(data);
        setCurrentLayer(layer);
        setVisibleCells({ featureCount: features.length, top3: buildTopThree(features) });
      } catch (error) {
        if (isCancelledRequest(error) || requestId !== requestIdRef.current) return;

        console.error("Fetch klaida:", error);
        loadedRef.current = null;
        setGeoData(null);
        setVisibleCells(NO_CELLS);
      }

      setDataVersion((version) => version + 1);
      setLoading(false);
    },
    [cancelRequest, selectedCounty, showLoadedCells, weights],
  );

  const scheduleFetch = useCallback(
    (map) => {
      clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => fetchMapData(map), FETCH_DEBOUNCE_MS);
    },
    [fetchMapData],
  );

  const handleViewportChange = useCallback(
    (map) => {
      mapRef.current = map;
      scheduleFetch(map);
    },
    [scheduleFetch],
  );

  // Reload the visible area when the weights or the county change.
  useEffect(() => {
    if (mapRef.current) {
      scheduleFetch(mapRef.current);
    }
  }, [scheduleFetch]);

  useEffect(
    () => () => {
      clearTimeout(debounceRef.current);
      abortRef.current?.abort();
    },
    [],
  );

  return {
    currentLayer,
    dataVersion,
    featureCount: visibleCells.featureCount,
    geoData,
    handleViewportChange,
    loading,
    top3: visibleCells.top3,
  };
}
