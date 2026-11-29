import { useCallback, useEffect, useRef, useState } from "react";
import { getFeatureId, getPopupId } from "./mapFeatures.js";

const PAN_DURATION_S = 0.25;
const AFTER_PAN_DELAY_MS = 280;
const MOBILE_POPUP_DELAY_MS = 300;
const MOBILE_SCROLL_DELAY_MS = 350;

// Selection of map cells and the state of their popups.
export function useFeaturePopups({ mapRef, containerRef, isMobile, language }) {
  const [popups, setPopups] = useState([]);
  const [selectedFeatureId, setSelectedFeatureId] = useState(null);
  const layerByFeatureRef = useRef(new WeakMap());
  const layerByIdRef = useRef(new Map());
  const popupTimeoutRef = useRef(null);

  useEffect(() => () => window.clearTimeout(popupTimeoutRef.current), []);

  const registerLayer = useCallback((feature, layer) => {
    layerByFeatureRef.current.set(feature, layer);

    const featureId = getFeatureId(feature);
    if (featureId == null) return;

    const key = String(featureId);
    const layerById = layerByIdRef.current;
    layerById.set(key, layer);
    layer.on("remove", () => {
      // The same cell may already be drawn by a newer layer.
      if (layerById.get(key) === layer) {
        layerById.delete(key);
      }
    });
  }, []);

  const getFeatureLatLng = useCallback((feature, fallbackLatLng) => {
    const layer =
      layerByFeatureRef.current.get(feature) ||
      layerByIdRef.current.get(String(getFeatureId(feature)));

    return layer?.getBounds ? layer.getBounds().getCenter() : fallbackLatLng;
  }, []);

  const getAnchorPoint = useCallback(
    (latlng) => {
      const map = mapRef.current;
      if (!map || !latlng) return null;

      const point = map.latLngToContainerPoint(latlng);
      if (!isMobile) return { x: point.x, y: point.y };

      const rect = map.getContainer().getBoundingClientRect();
      return { x: rect.left + point.x, y: rect.top + point.y };
    },
    [isMobile, mapRef],
  );

  const updateAnchors = useCallback(() => {
    if (!mapRef.current) return;

    setPopups((current) =>
      current.map((popup) => ({
        ...popup,
        anchorPoint: getAnchorPoint(popup.latlng) || popup.anchorPoint,
      })),
    );
  }, [getAnchorPoint, mapRef]);

  // The page layout depends on the length of the texts.
  useEffect(() => {
    const frameId = window.requestAnimationFrame(updateAnchors);
    return () => window.cancelAnimationFrame(frameId);
  }, [language, updateAnchors]);

  const openPopup = useCallback(
    (feature, fallbackLatLng) => {
      const latlng = getFeatureLatLng(feature, fallbackLatLng);
      const anchorPoint = getAnchorPoint(latlng);
      if (!anchorPoint) return;

      const id = getPopupId(feature);

      setPopups((current) => {
        const existing = current.find((popup) => popup.id === id);
        const popup = {
          id,
          feature,
          latlng,
          anchorPoint,
          offset: existing?.offset || {
            x: 22 + current.length * 18,
            y: -24 + current.length * 18,
          },
        };

        if (isMobile && !existing) return [popup];
        return [...current.filter((item) => item !== existing), popup];
      });
    },
    [getAnchorPoint, getFeatureLatLng, isMobile],
  );

  // Moves the cell above the popup, which covers the lower part of a phone screen.
  const panIntoView = useCallback(
    (feature, fallbackLatLng) => {
      const map = mapRef.current;
      const latlng = getFeatureLatLng(feature, fallbackLatLng);

      if (!map || !latlng) return latlng;

      const rect = map.getContainer().getBoundingClientRect();
      const point = map.latLngToContainerPoint(latlng);
      const desiredViewportY = Math.max(78, window.innerHeight * 0.23);
      const desiredX = rect.width / 2;
      const desiredY = Math.min(
        Math.max(desiredViewportY - rect.top, 44),
        Math.max(rect.height - 44, 44),
      );

      map.panBy([point.x - desiredX, point.y - desiredY], {
        animate: true,
        duration: PAN_DURATION_S,
      });

      window.setTimeout(() => {
        map.invalidateSize();
        updateAnchors();
      }, AFTER_PAN_DELAY_MS);

      return latlng;
    },
    [getFeatureLatLng, mapRef, updateAnchors],
  );

  const openAfterPan = useCallback(
    (feature, fallbackLatLng) => {
      const latlng = panIntoView(feature, fallbackLatLng);
      popupTimeoutRef.current = window.setTimeout(() => {
        openPopup(feature, latlng);
      }, MOBILE_POPUP_DELAY_MS);
    },
    [openPopup, panIntoView],
  );

  const selectFeature = useCallback((feature) => {
    setSelectedFeatureId(getPopupId(feature));
    window.clearTimeout(popupTimeoutRef.current);
  }, []);

  const handleFeatureClick = useCallback(
    (feature, latlng) => {
      selectFeature(feature);

      if (!isMobile) {
        openPopup(feature, latlng);
        return;
      }

      setPopups([]);
      openAfterPan(feature, latlng);
    },
    [isMobile, openAfterPan, openPopup, selectFeature],
  );

  const showFeature = useCallback(
    (feature) => {
      selectFeature(feature);

      if (!isMobile) {
        openPopup(feature);
        return;
      }

      setPopups([]);
      containerRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      popupTimeoutRef.current = window.setTimeout(() => {
        openAfterPan(feature);
      }, MOBILE_SCROLL_DELAY_MS);
    },
    [containerRef, isMobile, openAfterPan, openPopup, selectFeature],
  );

  const movePopup = useCallback((id, offset) => {
    setPopups((current) =>
      current.map((popup) => (popup.id === id ? { ...popup, offset } : popup)),
    );
  }, []);

  const closePopup = useCallback((id) => {
    setPopups((current) => current.filter((popup) => popup.id !== id));
    setSelectedFeatureId((current) => (current === id ? null : current));
  }, []);

  return {
    popups,
    selectedFeatureId,
    registerLayer,
    updateAnchors,
    handleFeatureClick,
    showFeature,
    movePopup,
    closePopup,
  };
}
