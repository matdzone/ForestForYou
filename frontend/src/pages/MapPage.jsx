import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { GeoJSON, MapContainer, Polygon, TileLayer, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import PageTopbar from "../components/PageTopbar";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import {
  getFeaturePopupRows,
  getLayerName,
  translateForestType,
  translatePlaceName,
} from "../features/map/formatters";
import { LITHUANIA_BOUNDARY_GEOJSON, LITHUANIA_MASK_RINGS } from "../features/map/lithuaniaBoundary";
import { useMapData } from "../features/map/useMapData";
import "./MapPage.css";

const COUNTY_BOUNDS = {
  "alytaus apskritis": [[53.86, 23.45], [54.82, 25.25]],
  "kauno apskritis": [[54.52, 22.78], [55.58, 25.05]],
  "klaipėdos apskritis": [[55.17, 20.86], [56.45, 22.38]],
  "klaipedos apskritis": [[55.17, 20.86], [56.45, 22.38]],
  "marijampolės apskritis": [[54.20, 22.50], [55.13, 23.78]],
  "marijampoles apskritis": [[54.20, 22.50], [55.13, 23.78]],
  "panevėžio apskritis": [[55.34, 23.45], [56.45, 25.60]],
  "panevezio apskritis": [[55.34, 23.45], [56.45, 25.60]],
  "šiaulių apskritis": [[55.55, 22.30], [56.48, 24.45]],
  "siauliu apskritis": [[55.55, 22.30], [56.48, 24.45]],
  "tauragės apskritis": [[55.00, 21.55], [56.05, 23.35]],
  "taurages apskritis": [[55.00, 21.55], [56.05, 23.35]],
  "telšių apskritis": [[55.65, 21.25], [56.45, 22.95]],
  "telsiu apskritis": [[55.65, 21.25], [56.45, 22.95]],
  "utenos apskritis": [[55.05, 24.55], [56.45, 26.85]],
  "vilniaus apskritis": [[54.05, 24.35], [55.55, 26.95]],
};

const LITHUANIA_BOUNDS = [[53.85, 20.75], [56.45, 26.95]];

function normalizeCountyName(county) {
  return county.trim().toLowerCase();
}

function getFeatureId(feature) {
  return feature?.id ?? feature?.properties?.id ?? null;
}

function getPopupId(feature) {
  const featureId = getFeatureId(feature);
  if (featureId != null) return String(featureId);

  const properties = feature?.properties || {};
  return [
    properties.layer,
    properties.municipality,
    properties.county,
    properties.forest_type,
    properties.final_score,
  ].join("|");
}

function getLayerCenterLatLng(layer, fallbackLatLng) {
  if (layer?.getBounds) {
    return layer.getBounds().getCenter();
  }

  return fallbackLatLng;
}

function MapWatcher({ onViewportChange, onMouseMove }) {
  useMapEvents({
    moveend(event) {
      onViewportChange(event.target);
    },
    zoomend(event) {
      onViewportChange(event.target);
    },
    mousemove(event) {
      onMouseMove(event.latlng);
    },
  });

  return null;
}

function InitialZoom({ selectedCounty, onViewportChange }) {
  const map = useMap();
  const onViewportChangeRef = useRef(onViewportChange);

  useEffect(() => {
    onViewportChangeRef.current = onViewportChange;
  }, [onViewportChange]);

  useEffect(() => {
    const bounds = COUNTY_BOUNDS[normalizeCountyName(selectedCounty || "")] || LITHUANIA_BOUNDS;

    const timeoutId = window.setTimeout(() => {
      map.invalidateSize();
      map.fitBounds(bounds, {
        animate: false,
        padding: [18, 18],
      });
      onViewportChangeRef.current(map);
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [map, selectedCounty]);

  return null;
}

function MapResizeHandler({ fullscreenKey }) {
  const map = useMap();

  useEffect(() => {
    const invalidateMapSize = () => {
      map.invalidateSize();
    };

    const timeoutId = window.setTimeout(invalidateMapSize, 0);
    const container = map.getContainer();
    const resizeObserver = new ResizeObserver(invalidateMapSize);
    resizeObserver.observe(container);
    window.addEventListener("resize", invalidateMapSize);
    document.addEventListener("fullscreenchange", invalidateMapSize);
    document.addEventListener("webkitfullscreenchange", invalidateMapSize);

    return () => {
      window.clearTimeout(timeoutId);
      resizeObserver.disconnect();
      window.removeEventListener("resize", invalidateMapSize);
      document.removeEventListener("fullscreenchange", invalidateMapSize);
      document.removeEventListener("webkitfullscreenchange", invalidateMapSize);
    };
  }, [map, fullscreenKey]);

  return null;
}

function getFeatureStyle(feature, hoveredFeature, selectedFeatureId, isMobile) {
  const score = feature?.properties?.final_score ?? 0;

  let fillColor = "#b85454";
  if (score > 0.8) fillColor = "#245a43";
  else if (score >= 0.6) fillColor = "#5d9d78";
  else if (score >= 0.4) fillColor = "#d8b94c";
  else if (score >= 0.2) fillColor = "#cf8646";

  let weight = 0.3;
  let fillOpacity = 0.72;

  if (feature === hoveredFeature) {
    weight = 2;
    fillOpacity = 0.8;
  }

  if (getPopupId(feature) === selectedFeatureId) {
    weight = isMobile ? 6 : 3;
    fillOpacity = isMobile ? 0.92 : 0.85;
  }

  return {
    color: "#ffffff",
    weight,
    fillColor,
    fillOpacity,
  };
}

function MapContent({ geoData, styleFeature, onEachFeature, handleViewportChange, handleMouseMove, coords, mapDataLoading, currentLayer, featureCount, selectedCounty, dataVersion, t, isMobile, toggleFullscreen, fullscreenKey }) {
  return (
    <>
      <MapWatcher
        onViewportChange={handleViewportChange}
        onMouseMove={handleMouseMove}
      />
      <InitialZoom
        selectedCounty={selectedCounty}
        onViewportChange={handleViewportChange}
      />
      <MapResizeHandler fullscreenKey={fullscreenKey} />
      <Polygon
        positions={LITHUANIA_MASK_RINGS}
        pathOptions={{
          color: "transparent",
          fillColor: "#eef3ee",
          fillOpacity: 0.72,
          interactive: false,
        }}
      />
      <GeoJSON
        data={LITHUANIA_BOUNDARY_GEOJSON}
        style={() => ({
          color: "#1f6b48",
          weight: 2.5,
          fillOpacity: 0,
          dashArray: "6 6",
          interactive: false,
        })}
      />
      {geoData?.features?.length > 0 && (
        <GeoJSON
          key={`${currentLayer}-${featureCount}-${selectedCounty}-${dataVersion}`}
          data={geoData}
          style={styleFeature}
          onEachFeature={onEachFeature}
        />
      )}
      {coords && (
        <div className="coords-box">
          {coords.lat.toFixed(5)}, {coords.lng.toFixed(5)}
        </div>
      )}
      {isMobile && (
        <button
          className="fullscreen-btn"
          onClick={toggleFullscreen}
          aria-label="Pilnas ekranas"
        >
          ⛶
        </button>
      )}
      {mapDataLoading && (
        <div className="loading">
          {t("mapLoading")}
        </div>
      )}
    </>
  );
}

function PopupConnectorLines({ popups, isMobile }) {
  return (
    <svg className="feature-popup-lines" aria-hidden="true">
      {popups.map((popup) => {
        const popupLeft = popup.anchorPoint.x + popup.offset.x;
        const popupTop = popup.anchorPoint.y + popup.offset.y;
        const mobilePopupPoint = {
          x: window.innerWidth / 2,
          y: Math.max(window.innerHeight * 0.3 + 42, 134),
        };

        return (
          <g className={isMobile ? "mobile-popup-connector" : ""} key={popup.id}>
            <line
              x1={isMobile ? popup.anchorPoint.x : popup.anchorPoint.x}
              y1={isMobile ? popup.anchorPoint.y : popup.anchorPoint.y}
              x2={isMobile ? mobilePopupPoint.x : popupLeft + 165}
              y2={isMobile ? mobilePopupPoint.y : popupTop + 42}
            />
            <circle cx={popup.anchorPoint.x} cy={popup.anchorPoint.y} r="4" />
          </g>
        );
      })}
    </svg>
  );
}

function DraggableInfoPopup({ anchorPoint, content, offset, onOffsetChange, onClose }) {
  const popupRef = useRef(null);
  const dragRef = useRef(null);

  const popupLeft = anchorPoint.x + offset.x;
  const popupTop = anchorPoint.y + offset.y;

  const handlePointerDown = (event) => {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      startOffset: offset,
    };
  };

  const handlePointerMove = (event) => {
    if (!dragRef.current || dragRef.current.pointerId !== event.pointerId) return;
    event.preventDefault();
    event.stopPropagation();

    const deltaX = event.clientX - dragRef.current.startX;
    const deltaY = event.clientY - dragRef.current.startY;
    onOffsetChange({
      x: dragRef.current.startOffset.x + deltaX,
      y: dragRef.current.startOffset.y + deltaY,
    });
  };

  const handlePointerUp = (event) => {
    event.stopPropagation();
    if (dragRef.current?.pointerId === event.pointerId) {
      dragRef.current = null;
    }
  };

  return (
    <div
      ref={popupRef}
      className="feature-popup-card"
      style={{
        left: popupLeft,
        top: popupTop,
      }}
    >
        <div
          className="feature-popup-header"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <strong>{content.title}</strong>
          <button
            className="feature-popup-close"
            type="button"
            onPointerDown={(event) => {
              event.preventDefault();
              event.stopPropagation();
            }}
            onClick={onClose}
            aria-label="Close"
          >
            ×
          </button>
        </div>
        <div className="feature-popup-content">
          {content.rows.map((row) => (
            <div
              className={`feature-popup-row ${row.spacing === "after" ? "has-spacing" : ""}`}
              key={row.label}
            >
              <div>
                <strong>{row.label}:</strong> {row.value}
              </div>
              {row.detail && (
                <div>
                  {row.detailLabel ? `${row.detailLabel}: ` : ""}
                  {row.detail}
                </div>
              )}
            </div>
          ))}
        </div>
    </div>
  );
}

export default function MapPage() {
  const { isAuthenticated, hasActivePlan, loading: authLoading } = useAuth();
  const { t, language } = useLanguage();
  const [searchParams] = useSearchParams();
  const [hoveredFeature, setHoveredFeature] = useState(null);
  const [selectedFeature, setSelectedFeature] = useState(null);
  const [selectedFeatureId, setSelectedFeatureId] = useState(null);
  const [weights, setWeights] = useState({
    restrictions: 40,
    soil: 30,
    road: 30,
  });
  const [weightInputs, setWeightInputs] = useState({
    restrictions: "40",
    soil: "30",
    road: "30",
  });
  const [popups, setPopups] = useState([]);

  const [isMobile, setIsMobile] = useState(window.innerWidth <= 760);
  const [fullscreenKey, setFullscreenKey] = useState(0);

  const selectedCounty = searchParams.get("county") || "";
  const {
    coords,
    currentLayer,
    dataVersion,
    featureCount,
    geoData,
    handleMouseMove,
    handleViewportChange,
    loading: mapDataLoading,
    top3,
  } = useMapData(weights, selectedCounty);

  const mapRef = useRef(null);
  const mapContainerRef = useRef(null);
  const featureLayerRef = useRef(new WeakMap());
  const featureLayerByIdRef = useRef(new Map());
  const popupTimeoutRef = useRef(null);

  const getLayerForFeature = useCallback((feature) => {
    const featureId = getFeatureId(feature);
    return (
      featureLayerRef.current.get(feature) ||
      (featureId != null ? featureLayerByIdRef.current.get(String(featureId)) : null)
    );
  }, []);

  const syncFullscreenState = useCallback(() => {
    const mapContainer = mapContainerRef.current;
    if (!mapContainer) return;

    setFullscreenKey((key) => key + 1);

    window.setTimeout(() => {
      mapRef.current?.invalidateSize();
    }, 80);
  }, []);

  const toggleFullscreen = useCallback(async () => {
    const mapContainer = mapContainerRef.current;
    if (!mapContainer) return;

    const fullscreenElement = document.fullscreenElement || document.webkitFullscreenElement;
    const exitFullscreen = document.exitFullscreen || document.webkitExitFullscreen;
    const requestFullscreen = mapContainer.requestFullscreen || mapContainer.webkitRequestFullscreen;

    if (fullscreenElement === mapContainer || mapContainer.classList.contains("is-map-fullscreen")) {
      mapContainer.classList.remove("is-map-fullscreen");
      document.body.classList.remove("map-fullscreen-lock");
      if (fullscreenElement && exitFullscreen) {
        const exitResult = exitFullscreen.call(document);
        if (exitResult?.catch) {
          await exitResult.catch(() => {});
        }
      }
      syncFullscreenState();
      return;
    }

    try {
      if (requestFullscreen) {
        await requestFullscreen.call(mapContainer);
      } else {
        throw new Error("Fullscreen API unavailable");
      }
    } catch {
      mapContainer.classList.add("is-map-fullscreen");
      document.body.classList.add("map-fullscreen-lock");
      syncFullscreenState();
    }
  }, [syncFullscreenState]);

  useEffect(() => {
    const handleResize = () => {
      setIsMobile(window.innerWidth <= 760);
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  useEffect(() => {
    document.addEventListener("fullscreenchange", syncFullscreenState);
    document.addEventListener("webkitfullscreenchange", syncFullscreenState);

    return () => {
      document.removeEventListener("fullscreenchange", syncFullscreenState);
      document.removeEventListener("webkitfullscreenchange", syncFullscreenState);
    };
  }, [syncFullscreenState]);

  useEffect(() => () => {
    window.clearTimeout(popupTimeoutRef.current);
    document.body.classList.remove("map-fullscreen-lock");
  }, []);

  const styleFeature = useCallback(
    (feature) => getFeatureStyle(feature, hoveredFeature, selectedFeatureId, isMobile),
    [hoveredFeature, selectedFeatureId, isMobile]
  );

  const getPopupAnchorPoint = useCallback((map, latlng) => {
    if (!map || !latlng) {
      return null;
    }

    const point = map.latLngToContainerPoint(latlng);
    if (isMobile) {
      const rect = map.getContainer().getBoundingClientRect();
      return { x: rect.left + point.x, y: rect.top + point.y };
    }

    return { x: point.x, y: point.y };
  }, [isMobile]);

  const updatePopupAnchor = useCallback((latlng) => {
    return getPopupAnchorPoint(mapRef.current, latlng);
  }, [getPopupAnchorPoint]);

  const updatePopupAnchors = useCallback((map = mapRef.current) => {
    if (!map) return;

    setPopups((current) => current.map((popup) => {
      return {
        ...popup,
        anchorPoint: getPopupAnchorPoint(map, popup.latlng) || popup.anchorPoint,
      };
    }));
  }, [getPopupAnchorPoint]);

  const getFeatureLatLng = useCallback((feature, fallbackLatLng) => {
    const layer = getLayerForFeature(feature);
    return getLayerCenterLatLng(layer, fallbackLatLng);
  }, [getLayerForFeature]);

  const panMobileFeatureIntoView = useCallback((feature, fallbackLatLng) => {
    const map = mapRef.current;
    const latlng = getFeatureLatLng(feature, fallbackLatLng);

    if (!isMobile || !map || !latlng) {
      return latlng;
    }

    const container = map.getContainer();
    const rect = container.getBoundingClientRect();
    const point = map.latLngToContainerPoint(latlng);
    const desiredViewportY = Math.max(78, window.innerHeight * 0.23);
    const desiredContainerY = Math.min(
      Math.max(desiredViewportY - rect.top, 44),
      Math.max(rect.height - 44, 44),
    );
    const desiredContainerX = rect.width / 2;

    map.panBy(
      [point.x - desiredContainerX, point.y - desiredContainerY],
      { animate: true, duration: 0.25 },
    );

    window.setTimeout(() => {
      map.invalidateSize();
      updatePopupAnchors(map);
    }, 280);

    return latlng;
  }, [getFeatureLatLng, isMobile, updatePopupAnchors]);

  const openFeaturePopup = useCallback((feature, fallbackLatLng) => {
    if (!feature || !mapRef.current) return;

    const latlng = getFeatureLatLng(feature, fallbackLatLng);

    if (!latlng) return;

    const point = getPopupAnchorPoint(mapRef.current, latlng);
    const popupId = getPopupId(feature);
    if (!point) return;

    setPopups((current) => {
      const existingIndex = current.findIndex((popup) => popup.id === popupId);
      const existing = existingIndex >= 0 ? current[existingIndex] : null;
      const nextPopup = {
        id: popupId,
        feature,
        latlng,
        anchorPoint: { x: point.x, y: point.y },
        offset: existing?.offset || {
          x: 22 + current.length * 18,
          y: -24 + current.length * 18,
        },
      };

      if (existingIndex >= 0) {
        return [
          ...current.slice(0, existingIndex),
          ...current.slice(existingIndex + 1),
          nextPopup,
        ];
      }

      return isMobile ? [nextPopup] : [...current, nextPopup];
    });
  }, [getFeatureLatLng, getPopupAnchorPoint, isMobile]);

  const handleMapViewportChange = useCallback((map) => {
    handleViewportChange(map);
    updatePopupAnchors(map);
  }, [handleViewportChange, updatePopupAnchors]);

  const onEachFeature = useCallback((feature, layer) => {
    featureLayerRef.current.set(feature, layer);
    const featureId = getFeatureId(feature);
    if (featureId != null) {
      featureLayerByIdRef.current.set(String(featureId), layer);
    }

    layer.on({
      mouseover: () => setHoveredFeature(feature),
      mouseout: () => setHoveredFeature(null),
      click: (event) => {
        setSelectedFeature(feature);
        setSelectedFeatureId(getPopupId(feature));
        event.originalEvent?.stopPropagation();
        if (!isMobile) {
          openFeaturePopup(feature, event.latlng);
          return;
        }

        setPopups([]);
        window.clearTimeout(popupTimeoutRef.current);
        const latlng = panMobileFeatureIntoView(feature, event.latlng);
        popupTimeoutRef.current = window.setTimeout(() => {
          openFeaturePopup(feature, latlng);
        }, 300);
      },
    });
  }, [isMobile, openFeaturePopup, panMobileFeatureIntoView]);

  const applyWeightChange = (field, rawValue, syncInput = true) => {
    let newValue = Number(rawValue);

    if (Number.isNaN(newValue)) newValue = 0;
    if (newValue < 0) newValue = 0;
    if (newValue > 100) newValue = 100;

    setWeights((previous) => {
      const otherSum =
        previous.restrictions + previous.soil + previous.road - previous[field];
      const allowedValue = Math.min(newValue, 100 - otherSum);
      const nextValue = allowedValue < 0 ? 0 : allowedValue;

      if (syncInput) {
        setWeightInputs((current) => ({
          ...current,
          [field]: String(nextValue),
        }));
      }

      return {
        ...previous,
        [field]: nextValue,
      };
    });
  };

  const handleWeightInputChange = (field, rawValue) => {
    if (!/^\d{0,3}$/.test(rawValue)) return;

    setWeightInputs((current) => ({
      ...current,
      [field]: rawValue,
    }));

    if (rawValue !== "") {
      applyWeightChange(field, rawValue);
    }
  };

  const handleWeightInputBlur = (field) => {
    if (weightInputs[field] === "") {
      applyWeightChange(field, 0);
    } else {
      setWeightInputs((current) => ({
        ...current,
        [field]: String(weights[field]),
      }));
    }
  };

  useEffect(() => {
    setPopups((current) => current.map((popup) => ({
      ...popup,
      anchorPoint: updatePopupAnchor(popup.latlng) || popup.anchorPoint,
    })));
  }, [language, updatePopupAnchor]);

  useEffect(() => {
    if (authLoading || !isAuthenticated || !hasActivePlan || !isMobile) {
      return;
    }

    const timeoutId = window.setTimeout(() => {
      mapContainerRef.current?.scrollIntoView({
        behavior: "auto",
        block: "center",
      });
    }, 120);

    return () => window.clearTimeout(timeoutId);
  }, [authLoading, hasActivePlan, isAuthenticated, isMobile]);

  const handleTop3Click = useCallback((item) => {
    const feature = item.feature;

    if (!feature) {
      return;
    }

    setSelectedFeature(feature);
    setSelectedFeatureId(getPopupId(feature));
    window.clearTimeout(popupTimeoutRef.current);

    if (!isMobile) {
      window.setTimeout(() => {
        openFeaturePopup(feature);
      }, 0);
      return;
    }

    setPopups([]);
    mapContainerRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });

    popupTimeoutRef.current = window.setTimeout(() => {
      const latlng = panMobileFeatureIntoView(feature);
      window.setTimeout(() => {
        openFeaturePopup(feature, latlng);
      }, 300);
    }, 350);
  }, [isMobile, openFeaturePopup, panMobileFeatureIntoView]);

  if (authLoading) {
    return <div className="loading">{t("mapAccessCheck")}</div>;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (!hasActivePlan) {
    return <Navigate to="/" replace />;
  }

  const weightSum = weights.restrictions + weights.soil + weights.road;
  const weightLabels = {
    restrictions: `${t("restrictions")}*`,
    soil: `${t("soil")}**`,
    road: `${t("roads")}***`,
  };
  const weightDescriptions = t("weightDescriptions");

  return (
    <div className="content">
      <PageTopbar />

      <div className="layout">
        <div className="map-column">
          <div className="map-shell">
            <div
              ref={mapContainerRef}
              className="map-container"
              style={{ position: "relative" }}
            >
              <MapContainer
                ref={mapRef}
                center={[55.2, 23.9]}
                zoom={7}
                minZoom={6}
                closePopupOnClick={false}
                preferCanvas
                style={{ height: "100%", width: "100%" }}
              >
                <TileLayer
                  attribution="© OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                <MapContent
                  geoData={geoData}
                  styleFeature={styleFeature}
                  onEachFeature={onEachFeature}
                  handleViewportChange={handleMapViewportChange}
                  handleMouseMove={handleMouseMove}
                  coords={coords}
                  mapDataLoading={mapDataLoading}
                  currentLayer={currentLayer}
                  featureCount={featureCount}
                  selectedCounty={selectedCounty}
                  dataVersion={dataVersion}
                  t={t}
                  isMobile={isMobile}
                  toggleFullscreen={toggleFullscreen}
                  fullscreenKey={fullscreenKey}
                />
              </MapContainer>
              {popups.length > 0 && (
                <div className="feature-popup-layer">
                  {!isMobile && <PopupConnectorLines popups={popups} isMobile={isMobile} />}
                  {popups.map((popup) => (
                    <DraggableInfoPopup
                      key={popup.id}
                      anchorPoint={popup.anchorPoint}
                      content={getFeaturePopupRows(popup.feature.properties || {}, language)}
                      offset={popup.offset}
                      onOffsetChange={(offset) => setPopups((current) => current.map((item) => (
                        item.id === popup.id ? { ...item, offset } : item
                      )))}
                      onClose={() => {
                        setPopups((current) => current.filter((item) => item.id !== popup.id));
                        if (selectedFeature === popup.feature || selectedFeatureId === popup.id) {
                          setSelectedFeature(null);
                          setSelectedFeatureId(null);
                        }
                      }}
                    />
                  ))}
                </div>
              )}
            </div>

            <div className="card legend-card">
              <h3>{t("legend")}</h3>
              <div className="legend">
                {[
                  ["green", t("excellent"), "0.8-1.0"],
                  ["light-green", t("good"), "0.6-0.8"],
                  ["yellow", t("average"), "0.4-0.6"],
                  ["orange", t("bad"), "0.2-0.4"],
                  ["red", t("veryBad"), "0.0-0.2"],
                ].map(([className, label, score]) => (
                  <div className="legend-row" key={className}>
                    <div className="legend-left">
                      <span className={`legend-box ${className}`} />
                      <span>{label}</span>
                    </div>
                    <span className="legend-score">{score}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="info-column">
          <div className="card status-card">
            <h3>{t("status")}</h3>
            <div className="status-main">
              {mapDataLoading ? t("dataLoadingShort") : t("dataReady")}
            </div>
            <div className="status-sub">
              <span className="status-tag">{getLayerName(currentLayer, language)}</span>
              <span className="status-tag">{t("objectCount")}: {featureCount}</span>
              {selectedCounty && (
                <span className="status-tag">
                  {translatePlaceName(selectedCounty, language, "county")}
                </span>
              )}
            </div>
          </div>

          <div className="card weights-panel">
            <h3>{t("userWeights")}</h3>
            {["restrictions", "soil", "road"].map((field) => (
              <div key={field} className="weight-block">
                <div className="label-row">
                  <span>{weightLabels[field]}</span>
                </div>
                <div className="weight-input-wrap">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={weights[field]}
                    onChange={(event) => applyWeightChange(field, event.target.value)}
                  />
                  <input
                    className="weight-number"
                    type="number"
                    min="0"
                    max="100"
                    value={weightInputs[field]}
                    onChange={(event) => handleWeightInputChange(field, event.target.value)}
                    onBlur={() => handleWeightInputBlur(field)}
                  />
                </div>
              </div>
            ))}

            <div className="weight-sum">
              {t("weightsSum")}: <strong>{weightSum}</strong> / 100
            </div>

            <div className="weight-descriptions">
              {["restrictions", "soil", "road"].map((field) => (
                <p key={field}>
                  <strong>{weightLabels[field]}</strong> {weightDescriptions[field]}
                </p>
              ))}
            </div>

            <div className="weight-note">{t("weightsNote")}</div>
          </div>

          <div className="card top3-panel">
            <h3>{t("top3")}</h3>
            {top3.length === 0 ? (
              <div className="top3-score">{t("noTop3")}</div>
            ) : (
              <div className="top3-list">
                {top3.map((item) => (
                  <div className="top3-item" key={item.rank}>
                    <div className="top3-rank">{item.rank}</div>
                    <div className="top3-content">
                      <div className="top3-title">
                        {item.rank} {t("rank")} - {translateForestType(item.forestType, language)}, {translatePlaceName(item.municipality, language, "municipality")}, {translatePlaceName(item.county, language, "county")}
                      </div>
                      <div className="top3-score">
                        {t("index")}: <strong>{item.score.toFixed(2)}</strong>
                      </div>
                      <button
                        className="top3-btn"
                        onClick={() => handleTop3Click(item)}
                      >
                        {t("openOnMap")}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
