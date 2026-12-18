// Land acquisition notices in the Tamil Nadu Government Gazette (p.acquisition, from the backend's index of the
// extraordinary gazettes). A notice that lists the plot's survey number is a hard stop until the Collector's office
// says the acquisition was dropped; notices for other surveys of the village, and notices whose survey list could
// not be read, are points to confirm. The gazette does not say when a notice was withdrawn or lapsed.
import { ADVERSE, CLEAR, CONFIRM, CRITICAL, MINOR, MODERATE, NOT_CHECKED } from "./checkStatus.js";
import { dmy } from "./dates.js";

export const ACQUISITION_RULE =
  "Right to Fair Compensation and Transparency in Land Acquisition, Rehabilitation and Resettlement Act, 2013, section 11(4): from the date a preliminary notification is published, no one may sell or otherwise transfer the land, or create any encumbrance on it, without the Collector's prior approval.";

const KIND = {
  notice: "notice",
  declaration: "declaration",
  "social impact study": "social impact study notification",
  amendment: "amendment",
  errata: "errata",
  withdrawal: "withdrawal",
};

/** "a land acquisition notice (TN Highways Act 2001, section 15(1)) dated 21 Nov 2025" */
export function noticeName(n) {
  const law = [n.act, n.sec].filter(Boolean).join(", ");
  return `a land acquisition ${KIND[n.kind] || "notice"}${law ? ` (${law})` : ""}${n.date ? ` dated ${dmy(n.date)}` : ""}`;
}

const forWhat = (n) => (n.purpose ? ` for ${n.purpose.replace(/\.$/, "")}` : "");
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const office = "the Special Tahsildar (Land Acquisition) or the Collector's office";

export const acquisition = {
  id: "acquisition",
  label: "Land acquisition notices",
  record: "gazette",
  source: (p) => p.acquisition?.source || "Tamil Nadu Government Gazette",
  deny: /\bno (land )?acquisition (notice|notification)s?\b|\bnot (notified|under acquisition)\b/i,
  resolve(p) {
    const A = p.acquisition;
    if (A?.status !== "ok")
      return {
        status: NOT_CHECKED,
        finding: "Gazette land acquisition notices not checked",
        badge: "Not checked",
        action: `Ask ${office} whether any acquisition notice covers ${p.village ? `${p.village} village` : "the village"}.`,
      };
    const village = p.village ? `${p.village} village` : "this village";
    const data = { named: A.named || [], village: A.village || [], unread: A.unread || [] };
    const named = data.named.filter((n) => n.kind !== "withdrawal");
    if (named.length) {
      const n = named[0];
      const finding = `S.No. ${n.match} is listed in ${noticeName(n)}${forWhat(n)}`;
      const ask = `Ask ${office} whether the acquisition of this survey went ahead, lapsed or was withdrawn, and get the answer in writing.`;
      const rule = named.some((x) => /RFCTLARR/.test(x.act)) ? ACQUISITION_RULE : "";
      if (A.withdrawal_after)
        return {
          status: CONFIRM,
          severity: MODERATE,
          finding: `${finding}; a later withdrawal notice for ${village} may have released it`,
          badge: "Listed, then withdrawn?",
          action: `Read the withdrawal notice to see whether it covers this survey. ${ask}`,
          rule,
          data,
        };
      return {
        status: ADVERSE,
        severity: CRITICAL,
        floor: "HIGH",
        finding,
        badge: "Listed in a notice",
        action: `Do not pay. ${ask}`,
        rule,
        data,
      };
    }
    if (data.named.length)
      return {
        status: CONFIRM,
        severity: MINOR,
        finding: `S.No. ${data.named[0].match} is listed in ${noticeName(data.named[0])}`,
        badge: "Withdrawal",
        action: `Confirm with ${office} that the earlier notice for this survey no longer applies.`,
        data,
      };
    if (A.village_total || A.unread_total) {
      const parts = [];
      if (A.village_total) parts.push(`${plural(A.village_total, "notice")} for other surveys`);
      if (A.unread_total) parts.push(`${plural(A.unread_total, "notice")} whose survey list could not be read`);
      const n = data.village[0] || data.unread[0];
      return {
        status: CONFIRM,
        severity: MINOR,
        finding: `Land acquisition in ${village}: ${parts.join(" and ")}${n ? `, the latest${forWhat(n)}` : ""}`,
        badge: "In the village",
        action: `Check the notices below and the land plan with ${office}, to confirm this survey is outside the land being taken.`,
        data,
      };
    }
    return {
      status: CLEAR,
      finding: `No land acquisition notice found for ${village} in the state gazette${A.years?.length === 2 ? ` (${A.years[0]} to ${A.years[1]})` : ""}`,
      badge: "None found",
      data,
    };
  },
};
