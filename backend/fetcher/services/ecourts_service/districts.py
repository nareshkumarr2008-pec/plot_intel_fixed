"""Tamil Nadu district codes on the eCourts district-court portal, and which court complex to offer first.

Codes as listed by services.ecourts.gov.in (casestatus/fillDistrict, state_code=10) on 27 Nov 2026.
The court complexes of a district are read live from the portal each time, because courts are added.
"""
from services.tamil import match_key

STATE_CODE = "10"
DISTRICTS = {
    "Ariyalur": "30", "Chengalpattu": "38", "Chennai": "13", "Coimbatore": "18", "Cuddalore": "20",
    "Dharmapuri": "1", "Dindigul": "27", "Erode": "24", "Kallakurichi": "35", "Kancheepuram": "31",
    "Kanniyakumari": "7", "Karur": "19", "Krishnagiri": "26", "Madurai": "15", "Mayiladuthurai": "34",
    "Nagapattinam": "6", "Namakkal": "5", "Perambalur": "23", "Pudukkottai": "2", "Ramanathapuram": "21",
    "Ranipet": "39", "Salem": "12", "Sivagangai": "29", "Tenkasi": "36", "Thanjavur": "17", "Theni": "4",
    "The Nilgiris": "16", "Thoothukudi": "9", "Tiruchirappalli": "8", "Tirunelveli": "3", "Tirupathur": "37",
    "Tiruppur": "33", "Tiruvallur": "32", "Tiruvannamalai": "22", "Tiruvarur": "25", "Vellore": "11",
    "Viluppuram": "10", "Virudhunagar": "14",
}
# Map and revenue spellings that sound different from the eCourts list.
_ALIASES = {"kanyakumari": "Kanniyakumari", "nilgiris": "The Nilgiris", "tuticorin": "Thoothukudi",
            "trichy": "Tiruchirappalli", "villupuram": "Viluppuram", "kanchipuram": "Kancheepuram",
            "tirupattur": "Tirupathur", "sivaganga": "Sivagangai"}
_BY_KEY = {match_key(name): name for name in DISTRICTS} | {match_key(a): n for a, n in _ALIASES.items()}


def find_district(name: str) -> tuple:
    """(eCourts district code, eCourts spelling) for a district name, or ("", "")."""
    hit = _BY_KEY.get(match_key(name or ""))
    return (DISTRICTS[hit], hit) if hit else ("", "")


def parse_complex(value: str, name: str) -> dict:
    """An option of the court-complex list: 'complex@establishments@flag'. Flag 'Y' means the portal
    also wants one establishment chosen inside the complex."""
    parts = value.split("@")
    return {"value": value, "name": name, "needs_establishment": len(parts) > 2 and parts[2] == "Y"}


def suggest_complex(complexes: list, taluk: str, district: str) -> str:
    """The complex at the parcel's taluk headquarters, else the district court complex, else the first."""
    def place(cx):
        return match_key(cx["name"].rsplit(",", 1)[-1])

    for want in (taluk, district):
        key = match_key(want or "")
        hit = next((cx for cx in complexes if key and place(cx) == key), None)
        if hit:
            return hit["value"]
    district_court = next((cx for cx in complexes if "district court" in cx["name"].lower()), None)
    return (district_court or (complexes[0] if complexes else {"value": ""}))["value"]
