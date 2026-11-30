// Stamp duty and registration fee, capital gains, and building value calculators.
import { useState } from "react";
import { fmtIN } from "../../lib/format.js";
import { AREA_UNITS, parseAmount } from "../units.js";
import { SALE_DEED, landGuidelineValue, saleDeedCharges } from "../stampDuty.js";
import { CESS_PCT, LATEST_CII_FY, capitalGains, fyLabel } from "../capitalGains.js";
import { buildingValue } from "../buildingValue.js";

const rs = (n) => `₹${fmtIN(n)}`;

function Money({ id, label, value, onChange, placeholder, hint }) {
  return (
    <label htmlFor={id}>
      {label}
      <input id={id} inputMode="decimal" placeholder={placeholder} value={value} onChange={(e) => onChange(e.target.value)} />
      {hint ? <small className="tl-sub">{hint}</small> : null}
    </label>
  );
}

const Disclaimer = ({ children }) => <div className="dhint tl-note">{children}</div>;

// ---------------------------------------------------------------- stamp duty and registration fee

export function StampDuty() {
  const [price, setPrice] = useState("");
  const [gvMode, setGvMode] = useState("rate"); // "rate" (per unit x area) or "total"
  const [gvRate, setGvRate] = useState("");
  const [gvUnit, setGvUnit] = useState("sqft");
  const [area, setArea] = useState("");
  const [gvTotal, setGvTotal] = useState("");
  const [building, setBuilding] = useState("");

  const p = parseAmount(price) ?? 0;
  const land =
    gvMode === "rate" ? landGuidelineValue(parseAmount(gvRate) ?? 0, parseAmount(area) ?? 0) : parseAmount(gvTotal) ?? 0;
  const r = saleDeedCharges({ price: p, landGuideline: land, buildingValue: parseAmount(building) ?? 0 });

  return (
    <>
      <div className="dhint">
        Sale deed in Tamil Nadu: {SALE_DEED.stampDutyPct}% stamp duty + {SALE_DEED.registrationFeePct}% registration fee,
        on the higher of the price in the deed and the guideline value.
      </div>
      <Money id="sdPrice" label="Price in the sale deed (₹)" value={price} onChange={setPrice} placeholder="e.g. 4500000" />
      <div className="tl-seg" role="radiogroup" aria-label="Guideline value given as">
        <label className="inl">
          <input type="radio" name="sdGv" checked={gvMode === "rate"} onChange={() => setGvMode("rate")} /> Guideline rate × area
        </label>
        <label className="inl">
          <input type="radio" name="sdGv" checked={gvMode === "total"} onChange={() => setGvMode("total")} /> Total guideline value
        </label>
      </div>
      {gvMode === "rate" ? (
        <div className="tl-row">
          <Money id="sdRate" label="Guideline rate (₹)" value={gvRate} onChange={setGvRate} placeholder="e.g. 3000" />
          <label htmlFor="sdUnit">
            per
            <select id="sdUnit" value={gvUnit} onChange={(e) => setGvUnit(e.target.value)}>
              {AREA_UNITS.filter((u) => ["sqft", "sqm", "cent", "acre", "hectare"].includes(u.id)).map((u) => (
                <option key={u.id} value={u.id}>
                  {u.label}
                </option>
              ))}
            </select>
          </label>
          <Money id="sdArea" label={`Land area (${AREA_UNITS.find((u) => u.id === gvUnit).short})`} value={area} onChange={setArea} />
        </div>
      ) : (
        <Money id="sdGvTotal" label="Land guideline value (₹)" value={gvTotal} onChange={setGvTotal} />
      )}
      <Money id="sdBuilding" label="Building value (₹, if any)" value={building} onChange={setBuilding} hint="Use the Building value tool to work it out." />

      {r.base > 0 && (
        <table className="dtab tl-res" id="sdRes">
          <tbody>
            <tr>
              <th>Guideline value (land + building)</th>
              <td>{rs(r.guidelineTotal)}</td>
            </tr>
            <tr>
              <th>Charged on</th>
              <td>
                {rs(r.base)} <small>({r.basedOn === "price" ? "the deed price" : "the guideline value, which is higher"})</small>
              </td>
            </tr>
            <tr>
              <th>Stamp duty ({SALE_DEED.stampDutyPct}%)</th>
              <td>{rs(r.stampDuty)}</td>
            </tr>
            <tr>
              <th>Registration fee ({SALE_DEED.registrationFeePct}%)</th>
              <td>{rs(r.registrationFee)}</td>
            </tr>
            <tr className="tl-sum">
              <th>Total</th>
              <td>
                <b>{rs(r.total)}</b>
                {r.pctOfPrice !== null && <small> ({r.pctOfPrice.toFixed(2)}% of the price)</small>}
              </td>
            </tr>
          </tbody>
        </table>
      )}
      <Disclaimer>
        Rates checked {SALE_DEED.checked} ({SALE_DEED.source}). Concessions (for example for women buyers) and other deeds
        (settlement, gift, release, partition) have different rates and caps: confirm with the Sub-Registrar. Fees for
        copies, e-stamping and the document writer are extra.
      </Disclaimer>
    </>
  );
}

// ---------------------------------------------------------------- capital gains

export function CapitalGains() {
  const [bought, setBought] = useState("");
  const [sold, setSold] = useState("");
  const [cost, setCost] = useState("");
  const [price, setPrice] = useState("");
  const [gv, setGv] = useState("");
  const [expenses, setExpenses] = useState("");
  const [impDate, setImpDate] = useState("");
  const [impCost, setImpCost] = useState("");
  const [resident, setResident] = useState(true);

  const before2001 = bought && bought < "2001-04-01";
  const r =
    bought && sold && parseAmount(price) !== null
      ? capitalGains({
          bought,
          sold,
          cost: parseAmount(cost) ?? 0,
          price: parseAmount(price) ?? 0,
          guidelineAtSale: parseAmount(gv) ?? 0,
          expenses: parseAmount(expenses) ?? 0,
          improvements: impDate && parseAmount(impCost) ? [{ date: impDate, cost: parseAmount(impCost) }] : [],
          residentIndividual: resident,
        })
      : null;

  return (
    <>
      <div className="tl-row">
        <label htmlFor="cgBought">
          Bought on
          <input id="cgBought" type="date" value={bought} onChange={(e) => setBought(e.target.value)} />
        </label>
        <label htmlFor="cgSold">
          Sold on
          <input id="cgSold" type="date" value={sold} onChange={(e) => setSold(e.target.value)} />
        </label>
      </div>
      <div className="tl-row">
        <Money
          id="cgCost"
          label={before2001 ? "Fair market value on 1 April 2001 (₹)" : "Purchase cost (₹)"}
          value={cost}
          onChange={setCost}
          hint={before2001 ? "Bought before 2001: the value on 1 April 2001 is used as the cost." : "Including stamp duty and registration paid."}
        />
        <Money id="cgPrice" label="Sale price in the deed (₹)" value={price} onChange={setPrice} />
      </div>
      <div className="tl-row">
        <Money id="cgGv" label="Guideline value on the sale date (₹, optional)" value={gv} onChange={setGv} />
        <Money id="cgExp" label="Selling expenses (₹, e.g. brokerage)" value={expenses} onChange={setExpenses} />
      </div>
      <div className="tl-row">
        <label htmlFor="cgImpDate">
          Improvement date (optional)
          <input id="cgImpDate" type="date" value={impDate} onChange={(e) => setImpDate(e.target.value)} />
        </label>
        <Money id="cgImpCost" label="Improvement cost (₹)" value={impCost} onChange={setImpCost} />
      </div>
      <label className="inl">
        <input type="checkbox" checked={resident} onChange={(e) => setResident(e.target.checked)} /> Seller is a resident
        individual or HUF
      </label>

      {r?.error && <div className="derr">{r.error}</div>}
      {r && !r.error && (
        <div id="cgRes">
          {r.usedGuideline && (
            <div className="dhint">
              The guideline value is more than 110% of the deed price, so it is taken as the sale price ({rs(r.saleValue)}).
            </div>
          )}
          {r.kind === "short" ? (
            <table className="dtab tl-res">
              <tbody>
                <tr>
                  <th>Held</th>
                  <td>24 months or less: short-term gain</td>
                </tr>
                <tr className="tl-sum">
                  <th>Short-term gain</th>
                  <td>
                    <b>{rs(r.plainGain)}</b>
                  </td>
                </tr>
              </tbody>
            </table>
          ) : (
            <table className="dtab tl-res">
              <tbody>
                <tr>
                  <th>Held</th>
                  <td>More than 24 months: long-term gain</td>
                </tr>
                <tr className={r.best === "plain" ? "tl-best" : ""}>
                  <th>{r.plain.rate}% without indexation</th>
                  <td>
                    gain {rs(r.plain.gain)} → tax {rs(r.plain.total)} <small>(incl. {CESS_PCT}% cess)</small>
                  </td>
                </tr>
                {r.indexed && (
                  <tr className={r.best === "indexed" ? "tl-best" : ""}>
                    <th>{r.indexed.rate}% with indexation</th>
                    <td>
                      indexed cost {rs(r.indexed.indexedCost + r.indexed.indexedImp)} (CII {r.indexed.ciiBuy} →{" "}
                      {r.indexed.ciiSell}), gain {rs(r.indexed.gain)} → tax {rs(r.indexed.total)}{" "}
                      <small>(incl. {CESS_PCT}% cess)</small>
                    </td>
                  </tr>
                )}
                <tr className="tl-sum">
                  <th>Lower tax</th>
                  <td>
                    <b>{rs(r[r.best].total)}</b> <small>({r.best === "indexed" ? "20% with indexation" : "12.5% without indexation"})</small>
                  </td>
                </tr>
              </tbody>
            </table>
          )}
          {r.indexedNote && <div className="dhint">{r.indexedNote}</div>}
          <Disclaimer>{r.note}</Disclaimer>
        </div>
      )}
      <Disclaimer>
        The 20%-with-indexation choice applies to property bought before 23 July 2024 and sold by a resident individual
        or HUF. Cost Inflation Index up to FY {fyLabel(LATEST_CII_FY)} (384). Rules checked November 2026.
      </Disclaimer>
    </>
  );
}

// ---------------------------------------------------------------- building value

export function BuildingValue() {
  const [area, setArea] = useState("");
  const [areaUnit, setAreaUnit] = useState("sqft");
  const [rate, setRate] = useState("");
  const [rateUnit, setRateUnit] = useState("sqm");
  const [age, setAge] = useState("");
  const [depr, setDepr] = useState("");
  const [maxDepr, setMaxDepr] = useState("");

  const ready = parseAmount(area) !== null && parseAmount(rate) !== null;
  const r = ready
    ? buildingValue({
        area: parseAmount(area),
        areaUnit,
        rate: parseAmount(rate),
        rateUnit,
        age: parseAmount(age) ?? 0,
        deprPerYear: parseAmount(depr) ?? 0,
        maxDepr: parseAmount(maxDepr) ?? 100,
      })
    : null;

  return (
    <>
      <div className="dhint">
        Building value = plinth area × construction rate, less depreciation for the building's age. Take the rate and the
        depreciation for your type of construction from the building value calculator on tnreginet.gov.in or from the
        Sub-Registrar.
      </div>
      <div className="tl-row">
        <Money id="bvArea" label="Plinth area" value={area} onChange={setArea} placeholder="e.g. 1200" />
        <label htmlFor="bvAreaUnit">
          Unit
          <select id="bvAreaUnit" value={areaUnit} onChange={(e) => setAreaUnit(e.target.value)}>
            <option value="sqft">Square feet</option>
            <option value="sqm">Square metre</option>
          </select>
        </label>
      </div>
      <div className="tl-row">
        <Money id="bvRate" label="Construction rate (₹)" value={rate} onChange={setRate} />
        <label htmlFor="bvRateUnit">
          per
          <select id="bvRateUnit" value={rateUnit} onChange={(e) => setRateUnit(e.target.value)}>
            <option value="sqm">Square metre (as in the PWD rates)</option>
            <option value="sqft">Square feet</option>
          </select>
        </label>
      </div>
      <div className="tl-row">
        <Money id="bvAge" label="Age (years)" value={age} onChange={setAge} />
        <Money id="bvDepr" label="Depreciation per year (%)" value={depr} onChange={setDepr} />
        <Money id="bvMax" label="Most depreciation allowed (%)" value={maxDepr} onChange={setMaxDepr} placeholder="100" />
      </div>
      {r && (
        <table className="dtab tl-res" id="bvRes">
          <tbody>
            <tr>
              <th>Cost when new</th>
              <td>{rs(r.newCost)}</td>
            </tr>
            <tr>
              <th>Depreciation</th>
              <td>
                {rs(r.depreciation)} <small>({r.deprPct.toFixed(1)}%)</small>
              </td>
            </tr>
            <tr className="tl-sum">
              <th>Building value</th>
              <td>
                <b>{rs(r.value)}</b>
              </td>
            </tr>
          </tbody>
        </table>
      )}
      <Disclaimer>
        The official PWD plinth-area rates and depreciation table are set by the Registration Department; this tool does
        the arithmetic only. Add the result to the land's guideline value in the Stamp duty tool.
      </Disclaimer>
    </>
  );
}
