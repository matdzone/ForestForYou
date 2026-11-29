import { useCallback, useEffect, useState } from "react";

const FULLSCREEN_CLASS = "is-map-fullscreen";
const BODY_LOCK_CLASS = "map-fullscreen-lock";
const FULLSCREEN_EVENTS = ["fullscreenchange", "webkitfullscreenchange"];
const RESIZE_DELAY_MS = 80;

// Uses the Fullscreen API and falls back to a CSS fullscreen mode (iPhone Safari).
export function useMapFullscreen(mapRef, containerRef) {
  const [fullscreenKey, setFullscreenKey] = useState(0);

  const syncFullscreenState = useCallback(() => {
    if (!containerRef.current) return;

    setFullscreenKey((key) => key + 1);

    window.setTimeout(() => {
      mapRef.current?.invalidateSize();
    }, RESIZE_DELAY_MS);
  }, [containerRef, mapRef]);

  const toggleFullscreen = useCallback(async () => {
    const container = containerRef.current;
    if (!container) return;

    const fullscreenElement = document.fullscreenElement || document.webkitFullscreenElement;
    const exitFullscreen = document.exitFullscreen || document.webkitExitFullscreen;
    const requestFullscreen = container.requestFullscreen || container.webkitRequestFullscreen;

    if (fullscreenElement === container || container.classList.contains(FULLSCREEN_CLASS)) {
      container.classList.remove(FULLSCREEN_CLASS);
      document.body.classList.remove(BODY_LOCK_CLASS);
      if (fullscreenElement && exitFullscreen) {
        await exitFullscreen.call(document)?.catch?.(() => {});
      }
      syncFullscreenState();
      return;
    }

    try {
      if (!requestFullscreen) {
        throw new Error("Fullscreen API unavailable");
      }
      await requestFullscreen.call(container);
    } catch {
      container.classList.add(FULLSCREEN_CLASS);
      document.body.classList.add(BODY_LOCK_CLASS);
      syncFullscreenState();
    }
  }, [containerRef, syncFullscreenState]);

  useEffect(() => {
    FULLSCREEN_EVENTS.forEach((eventName) => {
      document.addEventListener(eventName, syncFullscreenState);
    });

    return () => {
      FULLSCREEN_EVENTS.forEach((eventName) => {
        document.removeEventListener(eventName, syncFullscreenState);
      });
    };
  }, [syncFullscreenState]);

  useEffect(() => () => document.body.classList.remove(BODY_LOCK_CLASS), []);

  return { fullscreenKey, toggleFullscreen };
}
