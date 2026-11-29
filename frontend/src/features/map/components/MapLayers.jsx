import { useCallback, useEffect, useRef } from "react";
import { GeoJSON, Polygon } from "react-leaflet";
import { LITHUANIA_BOUNDARY_GEOJSON } from "../lithuaniaBoundary";
import { LITHUANIA_MASK_RINGS } from "../lithuaniaMask";
import { getFeatureStyle, getPopupId } from "../mapFeatures";

const MASK_STYLE = {
  color: "transparent",
  fillColor: "#eef3ee",
  fillOpacity: 0.72,
  interactive: false,
};

const BOUNDARY_STYLE = {
  color: "#1f6b48",
  weight: 2.5,
  fillOpacity: 0,
  dashArray: "6 6",
  interactive: false,
};

export function LithuaniaOutline() {
  return (
    <>
      <Polygon positions={LITHUANIA_MASK_RINGS} pathOptions={MASK_STYLE} />
      <GeoJSON data={LITHUANIA_BOUNDARY_GEOJSON} style={BOUNDARY_STYLE} />
    </>
  );
}

export function FeatureLayer({ data, selectedFeatureId, isMobile, onRegister, onFeatureClick }) {
  const styleFeature = useCallback(
    (feature) =>
      getFeatureStyle(feature, {
        isSelected: getPopupId(feature) === selectedFeatureId,
        isMobile,
      }),
    [selectedFeatureId, isMobile],
  );

  // Leaflet binds the handlers once, when a cell is created.
  const latestRef = useRef(null);
  useEffect(() => {
    latestRef.current = { selectedFeatureId, isMobile, onFeatureClick };
  });

  const onEachFeature = useCallback(
    (feature, layer) => {
      onRegister(feature, layer);

      // Only the hovered cell is restyled, not the whole layer.
      const restyle = (isHovered) => {
        const latest = latestRef.current;
        layer.setStyle(
          getFeatureStyle(feature, {
            isHovered,
            isSelected: getPopupId(feature) === latest.selectedFeatureId,
            isMobile: latest.isMobile,
          }),
        );
      };

      layer.on({
        mouseover: () => restyle(true),
        mouseout: () => restyle(false),
        click: (event) => {
          event.originalEvent?.stopPropagation();
          latestRef.current.onFeatureClick(feature, event.latlng);
        },
      });
    },
    [onRegister],
  );

  return <GeoJSON data={data} style={styleFeature} onEachFeature={onEachFeature} />;
}
