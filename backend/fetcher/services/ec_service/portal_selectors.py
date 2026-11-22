"""CSS selectors / link texts of the TNREGINET EC form (English locale)."""

EC_LINK_TEXT = "View/Download Encumbrance Certificate @ Free of Cost"

ZONE_SELECT = "#cmb_Zone"
DISTRICT_SELECT = "#cmb_District"
SRO_SELECT = "#cmb_SroName"
VILLAGE_SELECT = "#cmb_Village"
START_DATE_INPUT = "#txt_PeriodStartDt"
END_DATE_INPUT = "#txt_PeriodEndDt"
SURVEY_NO_INPUT = "#txt_SurveyNo"
SUBDIVISION_NO_INPUT = "#txt_SubDivisionNo"
ADD_BUTTON = "#btn_AddSurvey"
CAPTCHA_INPUT = "#txt_Captcha"
SEARCH_BUTTON = "#btn_SearchDoc"
CAPTCHA_IMAGE = "#captcha"

# The "Search By" radio group (name="DOC_SEARCH") - confirmed live via
# scripts/map_ec_search_modes.py. Only these 3 are exposed to the client;
# WADR_BLOCK_WISE ("Ward/Block Number") and PR_DOC_WISE aren't offered.
SEARCH_MODE_RADIO = {
    "survey": "#YEAR_WISE",
    "document": "#DOC_WISE",
    "plot_flat": "#PLOT_FLAT_WISE",
}

# Document Number mode fields - a completely different, simpler sub-form:
# no Zone/District/Village/date-range, just a statewide SRO pick (its own
# flat #cmb_SroName option list, NOT the Zone/District-cascaded one - see
# get_document_sros()) plus Document No/Year/Type.
DOCUMENT_NO_INPUT = "#txt_DocumentNo"
YEAR_SELECT = "#cmb_Year"
DOC_TYPE_SELECT = "#cmb_doc_type"

# Plot/Flat Number mode is the Survey Number form plus two optional extra
# "Add" rows layered on top of the same survey_no/sub_division fields.
PLOT_NO_INPUT = "#txt_PlotNo"
ADD_PLOT_BUTTON = "#btn_AddPlotDtl"
FLAT_NO_INPUT = "#txt_FlatNo"
ADD_FLAT_BUTTON = "#btn_AddFlatDtl"

# Confirmed live against a real successful search: the "Acknowledgement -
# Your PDF has been generated successfully!" page shows a "Click here" link
# (styled as a link; "to download PDF" alongside it is plain text, not part
# of the link's accessible name) and an "OK" button.
OK_BUTTON_TEXT = "OK"
DOWNLOAD_LINK_TEXT = "Click here"
