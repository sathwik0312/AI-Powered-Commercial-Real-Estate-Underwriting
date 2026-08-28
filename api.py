import os
import shutil
import mimetypes
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Any
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

# Import our MAS Orchestrator logic
from agents.orchestrator import Orchestrator
from agents.reconciler import Reconciler
from agents.modeler import Modeler
from agents.reviewer import Reviewer

app = FastAPI(title="Acquios MAS Dashboard API")

# Allow requests from our Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict to localhost:5173 or deployed domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("uploads", exist_ok=True)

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

@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_documents(
    om_file: UploadFile = File(...),
    rr_file: UploadFile = File(...)
):
    if not os.environ.get("GEMINI_API_KEY"):
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set on the server.")

    # 1. Save files locally temporarily
    om_path = f"uploads/{om_file.filename}"
    rr_path = f"uploads/{rr_file.filename}"
    
    with open(om_path, "wb") as f:
        shutil.copyfileobj(om_file.file, f)
    with open(rr_path, "wb") as f:
        shutil.copyfileobj(rr_file.file, f)
        
    try:
        model_name = "gemini-2.5-flash"
        
        # 2. Run MAS Pipeline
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
            discrepancies=[d.model_dump() for d in reconciliation_report.discrepancies]
        )
        
        # 3. If Reconciled, continue to Modeler and Reviewer
        if reconciliation_report.is_reconciled:
            modeler = Modeler()
            baseline_model = modeler.run_excel_architect(reconciliation_report, om_data.assumptions)
            
            reviewer = Reviewer(model_name=model_name)
            final_report = reviewer.run_senior_associate(
                baseline_model=baseline_model,
                reconciled_data=reconciliation_report,
                om_info=om_data.property_info,
                assumptions=om_data.assumptions
            )
            
            response_data.baseline_model = baseline_model.model_dump()
            response_data.confidence_score = final_report.confidence_score
            response_data.reviewer_summary = final_report.summary
            if final_report.stress_tests:
                response_data.stress_test = final_report.stress_tests[0].model_dump()

        return response_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Cleanup temp files
        if os.path.exists(om_path):
            os.remove(om_path)
        if os.path.exists(rr_path):
            os.remove(rr_path)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
