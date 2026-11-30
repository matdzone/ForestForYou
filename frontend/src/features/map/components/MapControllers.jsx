import { useEffect, useRef, useState } from "react";
import { useMap, useMapEvents } from "react-leaflet";
import { getMapBounds } from "../mapBounds";

export function MapWatcher({ onViewportChange }) {
  useMapEvents({
    moveend(event) {
      onViewportChange(event.target);
    },
    zoomend(event) {
      onViewportChange(event.target);
    },
  });

  return null;
}

export function InitialZoom({ selectedCounty, onViewportChange }) {
  const map = useMap();
  const onViewportChangeRef = useRef(onViewportChange);

  useEffect(() => {
    onViewportChangeRef.current = onViewportChange;
  }, [onViewportChange]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      map.invalidateSize();
      map.fitBounds(getMapBounds(selectedCounty), {
        animate: false,
        padding: [18, 18],
      });
      onViewportChangeRef.current(map);
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [map, selectedCounty]);

  return null;
}

export function MapResizeHandler({ fullscreenKey }) {
  const map = useMap();

  useEffect(() => {
    const invalidateMapSize = () => {
      map.invalidateSize();
    };

    const timeoutId = window.setTimeout(invalidateMapSize, 0);
    const resizeObserver = new ResizeObserver(invalidateMapSize);
    resizeObserver.observe(map.getContainer());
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

// Keeps its own state so that mouse movement does not rerender the whole page.
export function CoordsBox() {
  const [coords, setCoords] = useState(null);

  useMapEvents({
    mousemove(event) {
      setCoords(event.latlng);
    },
  });

  if (!coords) return null;

  return (
    <div className="coords-box">
      {coords.lat.toFixed(5)}, {coords.lng.toFixed(5)}
    </div>
  );
}
