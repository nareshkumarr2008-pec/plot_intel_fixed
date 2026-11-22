/** "1.2 km" / "850 m" from kilometres (legacy `kmTxt`; ruleText and the nearby/nuisance cards use it). */
export const kmTxt = (k) => (k < 1 ? `${Math.round(k * 1000)} m` : `${(+k).toFixed(1)} km`);
