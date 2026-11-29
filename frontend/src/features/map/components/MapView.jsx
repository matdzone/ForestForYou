import { useCallback, useEffect, useRef } from "react";
import { MapContainer, TileLayer } from "react-leaflet";
import { useLanguage } from "../../../context/LanguageContext";
import { useFeaturePopups } from "../useFeaturePopups";
import { useIsMobile } from "../useIsMobile";
import { useMapData } from "../useMapData";
import { useMapFullscreen } from "../useMapFullscreen";
import { useWeights } from "../useWeights";
import FeaturePopups from "./FeaturePopups";
import LegendCard from "./LegendCard";
import { CoordsBox, InitialZoom, MapResizeHandler, MapWatcher } from "./MapControllers";
import { FeatureLayer, LithuaniaOutline } from "./MapLayers";
import StatusCard from "./StatusCard";
import TopThreePanel from "./TopThreePanel";
import WeightsPanel from "./WeightsPanel";

const MAP_CENTER = [55.2, 23.9];
const MAP_STYLE = { height: "100%", width: "100%" };
const MOBILE_SCROLL_DELAY_MS = 120;

export default function MapView({ county }) {
  const { t, language } = useLanguage();
  const isMobile = useIsMobile();
  const mapRef = useRef(null);
  const containerRef = useRef(null);

  const { weights, weightInputs, setWeight, changeInput, blurInput } = useWeights();
  const { currentLayer, dataVersion, featureCount, geoData, handleViewportChange, loading, top3 } =
    useMapData(weights, county);
  const { fullscreenKey, toggleFullscreen } = useMapFullscreen(mapRef, containerRef);
  const {
    popups,
    selectedFeatureId,
    registerLayer,
    updateAnchors,
    handleFeatureClick,
    showFeature,
    movePopup,
    closePopup,
  } = useFeaturePopups({ mapRef, containerRef, isMobile, language });

  const handleMapChange = useCallback(
    (map) => {
      handleViewportChange(map);
      updateAnchors();
    },
    [handleViewportChange, updateAnchors],
  );

  useEffect(() => {
    if (!isMobile) return undefined;

    const timeoutId = window.setTimeout(() => {
      containerRef.current?.scrollIntoView({ behavior: "auto", block: "center" });
    }, MOBILE_SCROLL_DELAY_MS);

    return () => window.clearTimeout(timeoutId);
  }, [isMobile]);

  return (
    <div className="layout">
      <div className="map-column">
        <div className="map-shell">
          <div ref={containerRef} className="map-container">
            <MapContainer
              ref={mapRef}
              center={MAP_CENTER}
              zoom={7}
              minZoom={6}
              closePopupOnClick={false}
              preferCanvas
              style={MAP_STYLE}
            >
              <TileLayer
                attribution="© OpenStreetMap contributors"
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              <MapWatcher onViewportChange={handleMapChange} />
              <InitialZoom selectedCounty={county} onViewportChange={handleMapChange} />
              <MapResizeHandler fullscreenKey={fullscreenKey} />
              <LithuaniaOutline />
              {featureCount > 0 && (
                <FeatureLayer
                  key={dataVersion}
                  data={geoData}
                  selectedFeatureId={selectedFeatureId}
                  isMobile={isMobile}
                  onRegister={registerLayer}
                  onFeatureClick={handleFeatureClick}
                />
              )}
              <CoordsBox />
              {isMobile && (
                <button
                  type="button"
                  className="fullscreen-btn"
                  onClick={toggleFullscreen}
                  aria-label={t("fullscreen")}
                >
                  ⛶
                </button>
              )}
              {loading && <div className="loading">{t("mapLoading")}</div>}
            </MapContainer>
            <FeaturePopups
              popups={popups}
              isMobile={isMobile}
              onMove={movePopup}
              onClose={closePopup}
            />
          </div>

          <LegendCard />
        </div>
      </div>

      <div className="info-column">
        <StatusCard
          loading={loading}
          layer={currentLayer}
          featureCount={featureCount}
          county={county}
        />
        <WeightsPanel
          weights={weights}
          inputs={weightInputs}
          onChange={setWeight}
          onInputChange={changeInput}
          onInputBlur={blurInput}
        />
        <TopThreePanel items={top3} onShow={showFeature} />
      </div>
    </div>
  );
}
