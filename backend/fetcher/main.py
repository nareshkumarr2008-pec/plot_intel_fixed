"""Document fetcher for the PlotChoice map (python -m uvicorn main:app --port 8001).

Drives Chromium (Playwright) on the government portals; the person types each OTP or captcha.
"""
from fastapi import FastAPI

from core import session_store
from routes.ec_routes import router as ec_router
from routes.fmb_routes import router as fmb_router
from routes.view_patta_routes import router as view_patta_router
from routes.report_routes import router as report_router
from routes.upload_routes import router as upload_router
from routes.a_register_routes import router as a_register_router
from routes.tslr_routes import router as tslr_router
from routes.waqf_routes import router as waqf_router
from routes.tngis_routes import router as tngis_router
from routes.guideline_routes import router as guideline_router
from routes.ecourts_routes import router as ecourts_router

app = FastAPI(title="PlotChoice Document Fetcher", version="1.0.0")


@app.on_event("startup")
async def _start_session_reaper():
    session_store.start_reaper()


@app.get("/health")
async def health():
    return {"status": "ok", "services": ["view-patta", "fmb", "ec", "a-register", "tslr", "waqf", "tngis", "guideline", "ecourts"]}


app.include_router(view_patta_router)
app.include_router(fmb_router)
app.include_router(ec_router)
app.include_router(report_router)
app.include_router(upload_router)
app.include_router(a_register_router)
app.include_router(tslr_router)
app.include_router(waqf_router)
app.include_router(tngis_router)
app.include_router(guideline_router)
app.include_router(ecourts_router)