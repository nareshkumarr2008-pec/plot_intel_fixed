// Tool catalog, unique practical overviews, 4-step guides, and tailored glossaries per tool (PlotChoice).

export const HOME_TOOLS = [
  { id: "ec", group: "Registration & Records", label: "Encumbrance Certificate (EC)", headerTitle: "Online EC (Encumbrance Certificate)", needsParcel: false },
  { id: "patta", group: "Registration & Records", label: "Patta / Chitta", headerTitle: "Patta / Chitta (Rural & Natham)", needsParcel: true, manualLocation: true },
  { id: "tngis", group: "Registration & Records", label: "Patta + FMB (TNGIS)", headerTitle: "Patta + FMB (TNGIS GI Viewer)", needsParcel: true },
  { id: "fmb", group: "Registration & Records", label: "FMB Sketch", headerTitle: "FMB Sketch (Field Measurement Book)", needsParcel: true, manualLocation: true },
  { id: "areg", group: "Registration & Records", label: "A-Register (Land Type)", headerTitle: "A-Register Extract (Land Classification)", needsParcel: true, manualLocation: true },
  { id: "tslr", group: "Registration & Records", label: "TSLR (Town Land)", headerTitle: "TSLR Extract (Town Survey Land Register)", needsParcel: true, manualLocation: true },
  { id: "guideline", group: "Registration & Records", label: "Guideline Value", headerTitle: "Guideline Value (TNREGINET)", needsParcel: true, manualLocation: true },
  { id: "upload", group: "Registration & Records", label: "Upload EC / Patta", headerTitle: "Upload & Verify EC / Patta PDF", needsParcel: false },
  { id: "ecourts", group: "Courts & Approvals", label: "Court Cases (eCourts)", headerTitle: "District Court Cases (eCourts)", needsParcel: true, manualLocation: true },
  { id: "waqf", group: "Courts & Approvals", label: "Waqf Board Lands", headerTitle: "Tamil Nadu Waqf Board Land Check", needsParcel: true, manualLocation: true },
  { id: "rera", group: "Courts & Approvals", label: "TNRERA Check", headerTitle: "TNRERA Registered Projects Check", needsParcel: false },
  { id: "cmda", group: "Courts & Approvals", label: "CMDA Check", headerTitle: "CMDA Planning Permission Check", needsParcel: false },
  { id: "railway", group: "Proximity & Site Checks", label: "Railway Station", headerTitle: "Nearest Railway Station & Track Proximity", needsParcel: true, villageCoordFallback: true },
  { id: "bus", group: "Proximity & Site Checks", label: "Bus Stand", headerTitle: "Nearest Bus Stand & Local Stop", needsParcel: true, villageCoordFallback: true },
  { id: "burial", group: "Proximity & Site Checks", label: "Burial Ground", headerTitle: "Burial Ground Proximity Check", needsParcel: true },
  { id: "quarry", group: "Proximity & Site Checks", label: "Quarry Check", headerTitle: "Quarry & Mining Proximity Check", needsParcel: true },
  { id: "site", group: "Proximity & Site Checks", label: "Road, Water, Power, Flood & Soil", headerTitle: "Site Checks: Road, Water, Power, Flood & Soil", needsParcel: true },
  { id: "calculators", group: "Calculators & Lookups", label: "Stamp Duty, Converters & Lookups", headerTitle: "Calculators, Unit Converters & Glossary", needsParcel: false },
];

export const TOOL_GUIDE = {
  ec: {
    question: "Encumbrance Certificate (EC) — Check Title Transfers & Unreleased Loans",
    lead: "An EC lists every sale, gift, partition, mortgage, and court attachment registered against a survey number. PlotChoice also inspects your EC PDF for open mortgages that have no matching discharge receipt.",
    sourceTag: "Live from TNREGINET · Direct captcha lookup",
    steps: [
      "Search a village + survey number above (or pick Zone, District, SRO and Village below) to auto-fill office details.",
      "Review the auto-matched SRO and Village, or pick an alternate SRO match if your parcel sits near a sub-registrar boundary.",
      "Confirm the From / To period (5, 13, or 30 years), Survey number, and Sub-division, then click Get captcha.",
      "Enter the TNREGINET captcha to fetch the live EC PDF and review automatically flagged open loans.",
    ],
    note: "Parent surveys matter: if a plot was subdivided recently, earlier loans and sales often sit under the parent number (e.g. 148/1 before 148/1A2) and are searched automatically.",
    glossary: [
      ["Open Loan vs Receipt", "A registered mortgage without a later cancellation/discharge receipt may still be active with a bank or lender."],
      ["SRO vs Taluk Name", "Registration jurisdictions follow TNREGINET Sub-Registrar Offices, which frequently differ from the revenue taluk name."],
      ["Digitized Period", "Most Tamil Nadu SRO records are digitized from 1987 onward; older transactions may show under legacy index years."],
    ],
  },
  patta: {
    question: "Patta / Chitta — Confirm Current Revenue Owner & Extent",
    lead: "Patta / Chitta is the Revenue Department proof of possession showing registered owners, Patta number, land extent in Ares/Hectares, and wet (Nanjai) or dry (Punjai) status.",
    sourceTag: "Live from Tamil Nilam eServices · SMS OTP verified",
    steps: [
      "Load your plot by village + survey above (or select District, Taluk and Village below) to fill revenue details.",
      "Verify whether to search by Survey number + Sub-division or by Patta number, and edit if needed.",
      "Enter any 10-digit mobile number for the eservices SMS OTP (not saved to browser storage) and click Get OTP.",
      "Submit the OTP (and portal captcha if prompted) to view owner rows and download the verified extract.",
    ],
    note: "Always verify that the seller's name on the Sale Deed matches the latest Patta owner(s) and check whether it is an Individual Patta or Joint Patta.",
    glossary: [
      ["Joint vs Individual Patta", "Joint Patta lists multiple co-owners on one survey/sub-division; verify clear partition or consent before buying."],
      ["Nanjai / Punjai / Natham", "Nanjai = irrigated wetland; Punjai = rain-fed dry land; Grama Natham = village house-site settlement."],
      ["Core Chennai Rule", "Core Chennai taluks (like Aminjikarai or Mylapore) use TSLR rather than Rural Patta / Chitta."],
    ],
  },
  tngis: {
    question: "TNGIS GI Viewer — Patta, FMB Sketch & ULPIN in One Pull",
    lead: "Connects with your TNGIS GI Viewer session (one captcha per session, no mobile OTP needed) to pull ownership rows, land classification, FMB sketch, guideline value, and nearby government offices together.",
    sourceTag: "Live from TNGIS GI Viewer · Single-session login",
    steps: [
      "Load a plot by village and survey number above to pre-fill your Survey number and Sub-division.",
      "Check or edit the Survey number and Sub-division shown before starting the GI Viewer lookup.",
      "Solve the GI Viewer login captcha once if prompted (reused across plots while the service stays running).",
      "Click Fetch Patta + FMB to pull owner records, ULPIN, FMB sketch, and guideline data together.",
    ],
    note: "Best when checking multiple plots quickly without requesting repeated SMS OTPs on eservices.",
    glossary: [
      ["ULPIN (Bhu-Aadhaar)", "14-digit unique alphanumeric parcel ID tied to exact geospatial survey boundaries."],
      ["Survey Mismatch Guard", "PlotChoice compares the TNGIS popup survey against the selected parcel and blocks saving wrong-plot documents."],
    ],
  },
  fmb: {
    question: "FMB Sketch — Verify Exact Boundary Lengths & Sub-divisions",
    lead: "The Field Measurement Book (FMB) is the official scaled survey drawing showing metric side lengths, diagonal check lines (G-lines / ladders), and neighboring survey numbers.",
    sourceTag: "Live from Tamil Nilam eServices · Official PDF sketch",
    steps: [
      "Load the plot above or choose District, Taluk and Village manually to pre-fill the revenue location.",
      "Confirm the exact Survey number and Sub-division (use '-' if the survey is undivided).",
      "Enter a 10-digit mobile number and click Get OTP to trigger the eservices session.",
      "Enter the OTP to download and preview the scaled FMB sketch PDF against the layout plan.",
    ],
    note: "Compare the FMB dimensions and area against the seller's layout plan and physical compound wall on site.",
    glossary: [
      ["Ladder / G-Line", "Internal baseline triangles and offsets recorded by surveyors to reconstruct the exact polygon shape."],
      ["Sub-division Split", "Confirms whether your exact subdivision (e.g. 609/1A2) has been carved out in revenue sketches."],
    ],
  },
  areg: {
    question: "A-Register Extract — Check Government, Water-Body & Poramboke Restrictions",
    lead: "The village A-Register (Settlement Register) is the master land-classification book showing whether land is alienable private Ryotwari patta or prohibited government/communal land.",
    sourceTag: "Live from Tamil Nilam eServices · Settlement Register",
    steps: [
      "Load a plot above or pick District, Taluk and Village manually to populate the settlement details.",
      "Verify the Survey number and Sub-division before launching the eservices lookup.",
      "Enter a 10-digit mobile number and press Get OTP.",
      "Submit the OTP to check whether the parcel classifies as Private Ryotwari or Poramboke / Water-body land.",
    ],
    note: "A clean EC alone does not make Poramboke or Eri/lake land legal to buy — always inspect the A-Register remarks column.",
    glossary: [
      ["Ryotwari (Private)", "Transferable private land settled in the name of a patta holder."],
      ["Poramboke / Eri / Odai", "Government waste, water tank, canal, cart-track, temple (HR&CE), or anadheenam land where private sale is restricted."],
    ],
  },
  tslr: {
    question: "TSLR Extract — Urban Town Survey Land Register",
    lead: "Inside Chennai, corporations, and major municipalities, rural survey numbers are replaced by Town Survey Ward, Block, and T.S. numbers maintained in the Town Survey Land Register.",
    sourceTag: "Live from Tamil Nilam eServices · Urban TSLR",
    steps: [
      "Load a town plot above or pick the town manually to pre-fill Town and Survey details.",
      "Review or enter Town, Ward, Block, Town survey number, and Sub-division before submitting.",
      "Click Fill the TSLR form and select any matching Ward or Block offered from the portal dropdown.",
      "Enter your 10-digit mobile number, click Get OTP, and submit the OTP to extract the urban record.",
    ],
    note: "Look at the Adangal / Remarks column on the TSLR extract for Quit Rent, Sarkar Poramboke, or Corporation road flags.",
    glossary: [
      ["Ward & Block", "Two-level urban index replacing revenue village numbers inside city limits."],
      ["T.S. No (Town Survey)", "Urban parcel number mapped at city scale; check both old survey correlation and current T.S. sub-division."],
    ],
  },
  guideline: {
    question: "Guideline Value — Check Government Valuation & Stamp Duty Floor",
    lead: "TNREGINET sets minimum survey-wise (or street-wise in cities) valuation rates every revision cycle. Stamp duty and registration fees are calculated on the higher of agreement value or guideline value.",
    sourceTag: "Live from TNREGINET · No captcha required",
    steps: [
      "Load a plot above (or pick District, Taluk and Village) to pre-fill survey and optional EC registration office data.",
      "Review or adjust the Survey number, Sub-division, or Village name before querying TNREGINET.",
      "Click Get guideline value to query current Sq.Ft / Sq.Metre / Acre rates without a captcha.",
      "Use the returned valuation baseline to cross-check registration stamp duty and bank loan eligibility.",
    ],
    note: "For alphanumeric surveys like 35A, PlotChoice automatically checks both the exact entry and parent survey breakdown (e.g. 35/A1).",
    glossary: [
      ["Per Sq.Ft vs Per Acre", "House-site/residential classifications are quoted per Sq.Ft / Sq.Metre; agricultural classifications use Acre / Hectare."],
      ["Registration Cost Baseline", "Standard Tamil Nadu sale-deed charges apply 7% Stamp Duty + 2% Registration Fee on the assessed value."],
    ],
  },
  ecourts: {
    question: "Court Case Search — Check Civil & Title Litigation on eCourts",
    lead: "Queries district and taluk court complexes on services.ecourts.gov.in by party name (such as seller, previous owner, or mortgage claimant pulled from Patta/EC) to surface partition suits, injunctions, or attachment orders.",
    sourceTag: "Live from eCourts India · District Court Registry",
    steps: [
      "Load a plot first (or pick location manually) so court complexes for that District auto-load along with candidate owner names.",
      "Choose the District Court Complex, edit the Party / Seller name, Registration year, and Case status.",
      "Type the eCourts captcha shown on screen and click Search.",
      "Inspect any matching case numbers, CNR references, and next hearing stages before executing an agreement.",
    ],
    note: "Try searching both the seller's full name and prior buyer/seller names from the EC, as long-running title suits may list earlier owners.",
    glossary: [
      ["CNR Number", "16-character Case Number Record uniquely identifying each case across Indian courts."],
      ["Lis Pendens / Injunction", "Any pending suit affecting title makes transfer subject to the court's final decree under Section 52 of the Transfer of Property Act."],
    ],
  },
  waqf: {
    question: "Waqf Board Check — Verify Endowed Institutional Claims",
    lead: "Searches the Tamil Nadu Waqf Board survey register (tnwb.tn.gov.in) to check if the survey number is notified as a Waqf property.",
    sourceTag: "Live from TNWB Portal · Direct register check",
    steps: [
      "Load your plot above or choose District, Taluk and Village manually to pre-fill the parcel codes.",
      "Review or update the Survey number and Sub-division shown on screen, then click Get captcha.",
      "Enter the captcha from tnwb.tn.gov.in and click Search Waqf lands.",
      "Confirm no matching notified Waqf institution holds title or endowment restrictions over that survey number.",
    ],
    note: "Section 22A / Registration rules prohibit registering private transfers on notified Waqf survey numbers without formal Waqf Board clearance.",
    glossary: [
      ["Waqf Gazette Notification", "Official notification placing endowed survey parcels under Tamil Nadu Waqf Board supervision."],
    ],
  },
  rera: {
    question: "TNRERA Check — Verify Project & Layout Registration",
    lead: "Searches Tamil Nadu RERA registrations by layout/project name, promoter, village, or registration number to verify statutory disclosures, sanctioned plans, and expiry dates.",
    sourceTag: "Official TNRERA Public Register",
    steps: [
      "Load a plot above (optional) to pre-populate village search chips, or search directly by project / promoter name.",
      "Type keywords or select a village/survey chip and run the TNRERA search.",
      "Open any matching project row to review promoter details, approval status, and completion timeline.",
      "Download official PDF disclosures or match the verified RERA entry directly to your plot report.",
    ],
    note: "Applicable to plotted developments and apartments exceeding 500 m² or 8 units.",
    glossary: [
      ["Form C / Registration No.", "Official TN/RERA registration identifier confirming the promoter filed title, encumbrance, and completion timeline."],
    ],
  },
  cmda: {
    question: "CMDA Check — Verify Planning Permissions in Chennai Metropolitan Area",
    lead: "Searches Chennai Metropolitan Development Authority online planning permit registers for layout sanctions, building permissions, and completion records.",
    sourceTag: "Official CMDA Permit Register",
    steps: [
      "Load a plot above (optional) or type village, road, promoter, or PP file number into the search box.",
      "Switch to the CMDA register filter and run the lookup.",
      "Inspect returned layout sanctions, permit numbers, issue dates, and survey descriptions.",
      "Save any matching sanction to your Land Report and open the official document links.",
    ],
    note: "Match the survey number, village, and permit number before relying on a third-party approval copy.",
    glossary: [
      ["Planning Permission (PP)", "Formal land-use and building sanction issued by CMDA prior to local-body building permit."],
    ],
  },
  railway: {
    question: "Railway Proximity — Station Access & 500 m Track Buffer",
    lead: "Measures straight-line distance from the plot to the nearest railway station, railway line corridor, and Chennai Metro station (where applicable).",
    sourceTag: "PlotChoice Geospatial Transit Index",
    steps: [
      "Search a village (with or without survey number) above and click Load plot.",
      "View automatic straight-line distance to the nearest Southern Railway station.",
      "Check whether the plot falls inside the 500 m railway track warning band.",
      "Review Chennai Metro station distance for plots inside the Chennai Metro coverage area.",
    ],
    note: "Buildings near railway land/tracks (especially within 30–100 m / 500 m corridor) may require Southern Railway No Objection Certificate.",
    glossary: [
      ["Track Buffer", "Geospatial distance from survey boundary to mapped railway alignment for noise and NOC awareness."],
    ],
  },
  bus: {
    question: "Bus Connectivity — Nearest Main Bus Stand & Local Stop",
    lead: "Calculates distance from the parcel coordinates to Tamil Nadu's mapped inter-city bus stands and local bus stops.",
    sourceTag: "PlotChoice Geospatial Transit Index",
    steps: [
      "Search a village (with or without survey number) above and click Load plot.",
      "Inspect the nearest major inter-city TNSTC/MTC bus stand and distance in km.",
      "Inspect the closest local boarding stop for daily commute access.",
      "Click Refresh anytime after switching parcels to recalculate immediately.",
    ],
    note: "Helpful for assessing public transit access for residential plots and rental demand.",
    glossary: [
      ["Main Stand vs Stop", "Distinguishes major TNSTC/MTC bus termini from roadside local boarding stops."],
    ],
  },
  burial: {
    question: "Burial Ground Proximity — Check Distance & Overlap Risk",
    lead: "Checks whether any mapped burial or cremation ground touches or sits within setback distance of your parcel.",
    sourceTag: "Spatial Hazard & Buffer Check",
    steps: [
      "Search a village + survey number above (or pick a parcel on the map) and load it.",
      "Click Check Burial Ground (or review automatic proximity output) for distance to the nearest mapped site.",
      "Inspect distance badges for overlapping, adjacent (< 100 m), or clear parcels.",
      "Cross-check the official A-Register remarks for unmapped village burial poramboke plots.",
    ],
    note: "Even when OSM shows no nearby cemetery, confirm small village burial grounds against the official A-Register remarks.",
    glossary: [
      ["Local Setback Rules", "Tamil Nadu Panchayat / Municipal building rules prescribe minimum clearance from notified burial sites."],
    ],
  },
  quarry: {
    question: "Quarry & Mining Check — Identify Blasting & Buffer Zones",
    lead: "Checks mapped stone quarries and mining polygons/sites across Tamil Nadu against your plot boundary.",
    sourceTag: "TN Mines & Spatial Buffer Dataset",
    steps: [
      "Load your village + survey plot above or select a parcel on the interactive map.",
      "Review distance to the nearest active or historical quarry/mining polygon.",
      "Check whether the parcel lies inside the 300 m blasting safety restriction band.",
      "Include the verified quarry distance warning inside your downloadable Land Report.",
    ],
    note: "Active stone quarries carry statutory residential setback buffers under Tamil Nadu Minor Mineral Concession Rules (typically 300 m).",
    glossary: [
      ["300 m Safety Zone", "Statutory buffer restricting new inhabited layouts close to active quarry blasting operations."],
    ],
  },
  site: {
    question: "Combined Site & Hazard Checks — Roads, Water, Flood, Soil & Utilities",
    lead: "Inspects National Highway widening corridors, lakes/canals (water bodies), CGWB groundwater depth, SoilGrids soil group, overhead HT power lines, flood zones, aerodrome funnel, and defence boundaries.",
    sourceTag: "PlotChoice Multi-Layer Spatial Engine",
    steps: [
      "Load any survey parcel above or pick one from the interactive map.",
      "Review each spatial check card (NH road widening, water body encroachment, HT lines, flood & burial).",
      "Check CGWB groundwater depth trends and SoilGrids soil characteristics at the parcel centroid.",
      "Inspect airport height restriction zones (NOCAS) and defence perimeter flags before construction planning.",
    ],
    note: "Water-body overlap or NH road-widening overlap directly impacts buildable FSI and setback permissions.",
    glossary: [
      ["NH 60 m Modelled Corridor", "Highlights parcels intersecting or near mapped National Highway right-of-way expansion corridors."],
      ["HT Corridor", "Minimum horizontal/vertical safety clearance required near 110 kV / 230 kV overhead power lines."],
    ],
  },
  upload: {
    question: "Upload EC / Patta PDF — Auto-Parse Loans & Locate Survey on Map",
    lead: "Upload an EC PDF (tnreginet) or Patta PDF (eservices) you already downloaded. PlotChoice parses owner names, survey splits, and mortgage releases, then links straight to the map parcel.",
    sourceTag: "Local PDF Parser · Instant verification",
    steps: [
      "Choose your downloaded TNREGINET EC PDF or eServices Patta / Chitta PDF.",
      "Let PlotChoice extract survey numbers, document registrations, owners, and open mortgages.",
      "Review matched map plots and detected unreleased loans automatically.",
      "Open the parsed data in the Land Report or jump directly to the parcel on the map.",
    ],
    note: "Useful when TNREGINET or eservices already ran earlier and you want automated loan checking + full Land Report generation.",
    glossary: [
      ["Loan Pairing", "Automatically pairs mortgage/hypothecation deeds with subsequent receipt/discharge deeds by document reference or amount."],
    ],
  },
  calculators: {
    question: "Calculators, Unit Converters & SRO Lookup",
    lead: "Calculate Tamil Nadu Stamp Duty (7%) & Registration Fee (2%), Capital Gains, Flat Composite Value, Building Valuation, and convert Grounds, Cents, Acres, and Ares offline.",
    sourceTag: "Instant Tamil Nadu Property Utilities",
    steps: [
      "Pick a calculator tab (Stamp Duty, Capital Gains, Flat Value, Building Value, or Unit Converter).",
      "Enter parcel extent or agreement value using Grounds, Cents, Sq.Ft, Acres, or Hectares.",
      "Use the SRO & Village lookup tab to trace registration offices offline.",
      "Open the built-in terminology tab anytime for legal and revenue definitions.",
    ],
    note: "Includes a quick Tamil Nadu Sub-Registrar Office finder and comprehensive land-record glossary.",
    glossary: [
      ["Land Units in TN", "1 Ground = 2,400 sq ft · 1 Cent = 435.6 sq ft · 1 Acre = 100 Cents = 4,046.86 m² · 1 Hectare = 2.471 Acres."],
    ],
  },
};
