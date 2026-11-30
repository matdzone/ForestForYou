import { getScoreClass } from "./scoreClasses.js";

export function getFeatureId(feature) {
  return feature?.id ?? feature?.properties?.id ?? null;
}

export function getPopupId(feature) {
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

export function getFeatureStyle(feature, { isHovered = false, isSelected = false, isMobile } = {}) {
  const style = {
    color: "#ffffff",
    weight: 0.3,
    fillColor: getScoreClass(feature?.properties?.final_score ?? 0).color,
    fillOpacity: 0.72,
  };

  if (isSelected) {
    return { ...style, weight: isMobile ? 6 : 3, fillOpacity: isMobile ? 0.92 : 0.85 };
  }

  if (isHovered) {
    return { ...style, weight: 2, fillOpacity: 0.8 };
  }

  return style;
}
