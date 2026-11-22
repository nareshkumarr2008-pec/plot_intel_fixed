from core.config import TNREGINET_PROXY_ORIGIN

# TNREGINET's raw portal URL (no locale param) renders the EC form in Tamil,
# and its Zone/District/SRO/Village <option> text is Tamil too - so a typed
# English place name can never match it (that's why this used to be hardcoded
# to one numeric-code combo). Entering via ?UserLocaleID=en instead renders
# the SAME form - confirmed live, identical element ids in both languages
# (#cmb_Zone, #cmb_District, #cmb_SroName, #cmb_Village, #txt_PeriodStartDt/
# EndDt, #txt_SurveyNo, #txt_SubDivisionNo, #txt_Captcha, #btn_AddSurvey,
# #btn_SearchDoc, #captcha) - but with real English district/SRO/village
# names in the dropdowns, which is what makes generalized text matching
# actually possible here, same as vptax/guideline_value/view_patta/fmb.
PORTAL_HOST = "tnreginet.gov.in"
TNREGINET_ORIGIN = TNREGINET_PROXY_ORIGIN or f"https://{PORTAL_HOST}"
TNREGINET_HOME_URL = f"{TNREGINET_ORIGIN}/portal/?UserLocaleID=en"
ORIGIN_MODE = "PROXY" if TNREGINET_PROXY_ORIGIN else "DIRECT"

print(f"[ec] portal origin = {TNREGINET_ORIGIN} ({ORIGIN_MODE})", flush=True)
