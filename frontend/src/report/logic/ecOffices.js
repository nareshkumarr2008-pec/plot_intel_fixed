// Other registration offices of the plot's village (an office split, or the village moved to another office): the
// EC dialog looks the village up on every office's list and keeps what it found and searched in facts.ec_offices:
// { for: facts.ec.when, village, offices: [{ sro, district, village, closed, status, download_url, from, to }] }.
// status: "open" (not searched yet), "searched" (its EC PDF is read together with the main one) or "nil".

/** facts.ec_offices when it belongs to this EC (a later EC search makes an older lookup stale), else null */
export const ecOffices = (f) => (f.ec_offices && f.ec?.when && f.ec_offices.for === f.ec.when ? f.ec_offices : null);

/** statuses of an office whose EC has been searched */
export const SEARCHED = ["searched", "nil"];
