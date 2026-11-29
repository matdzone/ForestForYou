import { useCallback, useEffect, useRef, useState } from "react";
import proj4 from "proj4";
import { fetchGridData } from "../../services/mapApi.js";

const FETCH_DEBOUNCE_MS = 450;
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

async function fetchLayer(preferredLayer, query) {
  const data = await fetchGridData({ layer: preferredLayer, ...query });

  // Detailed cells may be missing for a part of the map.
  if (preferredLayer === "detail" && !data.features?.length) {
    return { layer: "coarse", data: await fetchGridData({ layer: "coarse", ...query }) };
  }

  return { layer: preferredLayer, data };
}

export function useMapData(weights, selectedCounty) {
  const [geoData, setGeoData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [currentLayer, setCurrentLayer] = useState("coarse");
  const [dataVersion, setDataVersion] = useState(0);
  const [top3, setTop3] = useState([]);
  const debounceRef = useRef(null);
  const lastRequestKeyRef = useRef("");
  const requestIdRef = useRef(0);
  const mapRef = useRef(null);

  const fetchMapData = useCallback(
    async (map) => {
      const preferredLayer = map.getZoom() >= DETAIL_MIN_ZOOM ? "detail" : "coarse";
      const bbox = mapBoundsToBbox(map);
      const requestKey = buildRequestKey(preferredLayer, bbox, weights, selectedCounty);

      if (requestKey === lastRequestKeyRef.current) {
        return;
      }

      lastRequestKeyRef.current = requestKey;
      const requestId = requestIdRef.current + 1;
      requestIdRef.current = requestId;
      setLoading(true);

      try {
        const { layer, data } = await fetchLayer(preferredLayer, {
          bbox,
          weights,
          county: selectedCounty,
        });

        if (requestId !== requestIdRef.current) return;

        setGeoData(data);
        setCurrentLayer(layer);
        setTop3(buildTopThree(data?.features || []));
      } catch (error) {
        if (requestId !== requestIdRef.current) return;

        console.error("Fetch klaida:", error);
        setGeoData(null);
        setTop3([]);
      }

      setDataVersion((version) => version + 1);
      setLoading(false);
    },
    [selectedCounty, weights],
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

  useEffect(() => () => clearTimeout(debounceRef.current), []);

  return {
    currentLayer,
    dataVersion,
    featureCount: geoData?.features?.length || 0,
    geoData,
    handleViewportChange,
    loading,
    top3,
  };
}
