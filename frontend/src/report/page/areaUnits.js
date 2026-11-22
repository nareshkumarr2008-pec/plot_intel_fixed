/** Plot area in sq ft and acres from the map area (m²). */
export const areaUnits = (p) => ({ sqft: p.area_sqm * 10.7639, acres: p.area_sqm / 4046.86 });
