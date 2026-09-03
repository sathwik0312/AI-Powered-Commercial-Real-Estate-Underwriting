import os
import json
import time
import uuid
import logging
from collections import defaultdict
import asyncio

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from typing import Optional, List, Any
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

# Import our MAS Orchestrator logic
from agents.orchestrator import Orchestrator
from agents.extractors import Extractors
from agents.reconciler import Reconciler
from agents.modeler import Modeler
from agents.reviewer import Reviewer
from agents.timeouts import StageTimeoutError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AcquiosAPI")

app = FastAPI(title="Acquios MAS Dashboard API")

# Comma-separated list, e.g. "https://acquios.example.com,https://acquios-app.example.com".
# Defaults to "*" so local dev keeps working unconfigured.
_allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "*")
ALLOWED_ORIGINS = ["*"] if _allowed_origins_env == "*" else [o.strip() for o in _allowed_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# FastAPI/Starlette impose no default cap on request body size, so an
# unauthenticated /api/analyze would otherwise accept an unbounded upload.
# Reject oversized requests by Content-Length before the body is even read.
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

@app.middleware("http")
async def limit_upload_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_UPLOAD_BYTES:
        return JSONResponse(
            status_code=413,
            content={"detail": f"Upload too large (max {MAX_UPLOAD_MB}MB)."},
        )
    return await call_next(request)

os.makedirs("uploads", exist_ok=True)

@app.get("/health")
async def health():
    return {"status": "ok"}

# --- Public traffic guardrails ---
RATE_LIMIT_WINDOW = int(os.environ.get("RATE_LIMIT_WINDOW", "60"))
RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("RATE_LIMIT_MAX_REQUESTS", "5"))
# This is the most expensive demo per click of the three sibling projects —
# 6 agents per run, 2 in parallel, plus a second Excel Architect pass for
# the stress test — so the global cap matters more here than a per-IP limit.
MAX_CONCURRENT_RUNS = int(os.environ.get("MAX_CONCURRENT_RUNS", "3"))

# ponytail: in-memory per-process sliding window, fine for a single-instance
# deploy; swap for a shared store (Redis) if this ever runs behind multiple
# workers/replicas.
_rate_buckets: dict[str, list[float]] = defaultdict(list)
_run_slots = asyncio.Semaphore(MAX_CONCURRENT_RUNS)


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    bucket = _rate_buckets[client_ip]
    while bucket and now - bucket[0] > RATE_LIMIT_WINDOW:
        bucket.pop(0)
    if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: max {RATE_LIMIT_MAX_REQUESTS} analyses per {RATE_LIMIT_WINDOW}s. Please wait and try again.",
        )
    bucket.append(now)


def _check_credentials() -> None:
    if not (os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") and os.environ.get("GOOGLE_CLOUD_PROJECT")):
        raise HTTPException(
            status_code=500,
            detail="Vertex AI credentials are not configured (GOOGLE_APPLICATION_CREDENTIALS / GOOGLE_CLOUD_PROJECT missing).",
        )


# Validate by actual content, not the claimed filename/extension, before
# anything reaches pdfplumber/pandas. PDF and XLSX both have unambiguous
# magic bytes; XLSX is a ZIP container under the hood.
def _validate_pdf_bytes(data: bytes, label: str) -> None:
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail=f"{label} does not look like a valid PDF file.")


def _validate_xlsx_bytes(data: bytes, label: str) -> None:
    if not data.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail=f"{label} does not look like a valid Excel (.xlsx) file.")


def _save_upload(data: bytes, filename: str) -> str:
    # uuid-prefixed so concurrent requests (now allowed, up to
    # MAX_CONCURRENT_RUNS) can't collide on the same temp filename —
    # especially likely once visitors start clicking the same sample button.
    path = f"uploads/{uuid.uuid4().hex}_{filename}"
    with open(path, "wb") as f:
        f.write(data)
    return path


def _cleanup(*paths: str) -> None:
    for p in paths:
        if os.path.exists(p):
            os.remove(p)


class AnalyzeResponse(BaseModel):
    is_reconciled: bool
    om_property_name: str
    om_stated_occupancy: float
    rent_roll_total_units: int
    rent_roll_monthly_rent: float
    rent_roll_gross_potential_rent: float
    discrepancies: List[dict]
    # Optionally return the model if reconciled
    baseline_model: Optional[dict] = None
    confidence_score: Optional[float] = None
    reviewer_summary: Optional[str] = None
    stress_test: Optional[dict] = None


def _run_pipeline_sync(rr_path: str, om_path: str) -> dict:
    """The full 6-agent pipeline, run synchronously. Shared by both the
    blocking /api/analyze endpoint and (via run_in_threadpool/executor)
    the streaming endpoint's per-stage calls."""
    model_name = "gemini-2.5-flash"

    orchestrator = Orchestrator(model_name=model_name)
    rent_roll_data, om_data = orchestrator.process_property_files(rr_path, om_path)

    reconciler = Reconciler(model_name=model_name)
    reconciliation_report = reconciler.run_auditor(rent_roll_data, om_data)

    response_data = AnalyzeResponse(
        is_reconciled=reconciliation_report.is_reconciled,
        om_property_name=om_data.property_info.property_name,
        om_stated_occupancy=om_data.property_info.stated_occupancy_rate,
        rent_roll_total_units=rent_roll_data.total_occupied + rent_roll_data.total_vacant,
        rent_roll_monthly_rent=rent_roll_data.total_monthly_rent,
        rent_roll_gross_potential_rent=rent_roll_data.total_gross_potential_rent,
        discrepancies=[d.model_dump() for d in reconciliation_report.discrepancies],
    )

    if reconciliation_report.is_reconciled:
        modeler = Modeler()
        baseline_model = modeler.run_excel_architect(reconciliation_report, om_data.assumptions)
        stressed_model = modeler.run_stress_test(reconciliation_report, om_data.assumptions)

        reviewer = Reviewer(model_name=model_name)
        final_report = reviewer.run_senior_associate(
            baseline_model=baseline_model,
            stressed_model=stressed_model,
            reconciled_data=reconciliation_report,
            om_info=om_data.property_info,
            assumptions=om_data.assumptions,
        )

        response_data.baseline_model = baseline_model.model_dump()
        response_data.confidence_score = final_report.confidence_score
        response_data.reviewer_summary = final_report.summary
        if final_report.stress_tests:
            response_data.stress_test = final_report.stress_tests[0].model_dump()

    return response_data.model_dump()


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_documents(
    request: Request,
    om_file: UploadFile = File(...),
    rr_file: UploadFile = File(...)
):
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)
    _check_credentials()

    if _run_slots.locked():
        raise HTTPException(
            status_code=503,
            detail=f"Server is at capacity ({MAX_CONCURRENT_RUNS} concurrent analyses running). Please try again shortly.",
        )

    om_bytes = await om_file.read()
    rr_bytes = await rr_file.read()
    _validate_pdf_bytes(om_bytes, "Offering Memorandum")
    _validate_xlsx_bytes(rr_bytes, "Rent Roll")

    om_path = _save_upload(om_bytes, om_file.filename)
    rr_path = _save_upload(rr_bytes, rr_file.filename)

    await _run_slots.acquire()
    try:
        result = await run_in_threadpool(_run_pipeline_sync, rr_path, om_path)
        return result
    except StageTimeoutError as e:
        raise HTTPException(status_code=504, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        _run_slots.release()
        _cleanup(om_path, rr_path)


# --- Streaming variant: reports each of the 6 agents' start/complete live ---

STAGES = {
    "analyst_manager": "Analyst Manager",
    "rent_roll_specialist": "Rent Roll Specialist",
    "om_specialist": "OM Specialist",
    "auditor": "Auditor",
    "excel_architect_baseline": "Excel Architect (Baseline)",
    "excel_architect_stress": "Excel Architect (Stress Test)",
    "senior_associate": "Senior Associate",
}


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


async def _run_pipeline_stream(om_path: str, rr_path: str):
    model_name = "gemini-2.5-flash"
    try:
        yield _sse("stage_start", {"stage": "analyst_manager", "name": STAGES["analyst_manager"]})
        yield _sse("stage_start", {"stage": "rent_roll_specialist", "name": STAGES["rent_roll_specialist"]})
        yield _sse("stage_start", {"stage": "om_specialist", "name": STAGES["om_specialist"]})

        extractors = Extractors(model_name=model_name)
        loop = asyncio.get_event_loop()
        rr_future = loop.run_in_executor(None, extractors.run_rent_roll_specialist, rr_path)
        om_future = loop.run_in_executor(None, extractors.run_om_specialist, om_path)
        pending = {rr_future: "rent_roll_specialist", om_future: "om_specialist"}
        results = {}

        while pending:
            done, _ = await asyncio.wait(pending.keys(), return_when=asyncio.FIRST_COMPLETED)
            for fut in done:
                stage_key = pending.pop(fut)
                results[stage_key] = fut.result()  # re-raises the worker's exception here, if any
                yield _sse("stage_complete", {"stage": stage_key, "name": STAGES[stage_key]})

        yield _sse("stage_complete", {"stage": "analyst_manager", "name": STAGES["analyst_manager"]})
        rent_roll_data = results["rent_roll_specialist"]
        om_data = results["om_specialist"]

        yield _sse("stage_start", {"stage": "auditor", "name": STAGES["auditor"]})
        reconciler = Reconciler(model_name=model_name)
        reconciliation_report = await run_in_threadpool(reconciler.run_auditor, rent_roll_data, om_data)
        yield _sse("stage_complete", {
            "stage": "auditor", "name": STAGES["auditor"],
            "is_reconciled": reconciliation_report.is_reconciled,
        })

        payload = {
            "is_reconciled": reconciliation_report.is_reconciled,
            "om_property_name": om_data.property_info.property_name,
            "om_stated_occupancy": om_data.property_info.stated_occupancy_rate,
            "rent_roll_total_units": rent_roll_data.total_occupied + rent_roll_data.total_vacant,
            "rent_roll_monthly_rent": rent_roll_data.total_monthly_rent,
            "rent_roll_gross_potential_rent": rent_roll_data.total_gross_potential_rent,
            "discrepancies": [d.model_dump() for d in reconciliation_report.discrepancies],
            "baseline_model": None, "confidence_score": None, "reviewer_summary": None, "stress_test": None,
        }

        if reconciliation_report.is_reconciled:
            yield _sse("stage_start", {"stage": "excel_architect_baseline", "name": STAGES["excel_architect_baseline"]})
            modeler = Modeler()
            baseline_model = await run_in_threadpool(modeler.run_excel_architect, reconciliation_report, om_data.assumptions)
            yield _sse("stage_complete", {"stage": "excel_architect_baseline", "name": STAGES["excel_architect_baseline"]})

            yield _sse("stage_start", {"stage": "excel_architect_stress", "name": STAGES["excel_architect_stress"]})
            stressed_model = await run_in_threadpool(modeler.run_stress_test, reconciliation_report, om_data.assumptions)
            yield _sse("stage_complete", {"stage": "excel_architect_stress", "name": STAGES["excel_architect_stress"]})

            yield _sse("stage_start", {"stage": "senior_associate", "name": STAGES["senior_associate"]})
            reviewer = Reviewer(model_name=model_name)
            final_report = await run_in_threadpool(
                reviewer.run_senior_associate,
                baseline_model, stressed_model, reconciliation_report,
                om_data.property_info, om_data.assumptions,
            )
            yield _sse("stage_complete", {"stage": "senior_associate", "name": STAGES["senior_associate"]})

            payload["baseline_model"] = baseline_model.model_dump()
            payload["confidence_score"] = final_report.confidence_score
            payload["reviewer_summary"] = final_report.summary
            if final_report.stress_tests:
                payload["stress_test"] = final_report.stress_tests[0].model_dump()

        yield _sse("done", payload)

    except Exception as e:
        logger.error(f"Pipeline stream failed: {e}")
        yield _sse("error", {"message": str(e)})
    finally:
        _run_slots.release()
        _cleanup(om_path, rr_path)


@app.post("/api/analyze/stream")
async def analyze_documents_stream(
    request: Request,
    om_file: UploadFile = File(...),
    rr_file: UploadFile = File(...),
):
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)
    _check_credentials()

    if _run_slots.locked():
        raise HTTPException(
            status_code=503,
            detail=f"Server is at capacity ({MAX_CONCURRENT_RUNS} concurrent analyses running). Please try again shortly.",
        )

    om_bytes = await om_file.read()
    rr_bytes = await rr_file.read()
    _validate_pdf_bytes(om_bytes, "Offering Memorandum")
    _validate_xlsx_bytes(rr_bytes, "Rent Roll")

    om_path = _save_upload(om_bytes, om_file.filename)
    rr_path = _save_upload(rr_bytes, rr_file.filename)

    await _run_slots.acquire()
    return StreamingResponse(
        _run_pipeline_stream(om_path, rr_path),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Pre-loaded public sample scenarios ---
# Only files confirmed self-created/synthetic (verified content, not sourced
# from the web) are exposed here — see data/ for the rest of the fixtures,
# which stay local-dev-only.
SAMPLE_FILES = {
    "sable_creek_om": ("data/sable_creek_om.pdf", "application/pdf", "sable_creek_om.pdf"),
    "sable_creek_rr_matched": (
        "data/mock_rent_roll2.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "sable_creek_rent_roll.xlsx",
    ),
    "sable_creek_rr_mismatched": (
        "data/sable_creek_rr_mismatched.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "sable_creek_rent_roll_mismatched.xlsx",
    ),
}


@app.get("/api/samples/{sample_id}")
async def get_sample(sample_id: str):
    if sample_id not in SAMPLE_FILES:
        raise HTTPException(status_code=404, detail="Unknown sample.")
    path, media_type, filename = SAMPLE_FILES[sample_id]
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Sample file missing on server.")
    return FileResponse(path, media_type=media_type, filename=filename)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
