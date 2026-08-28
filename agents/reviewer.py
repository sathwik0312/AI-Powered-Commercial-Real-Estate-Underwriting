from google import genai
from pydantic import ValidationError

from agents.models import (
    DCFModelOutput, 
    MarketAssumptions, 
    ReconciliationReport, 
    FinalReviewReport,
    PropertyInfo
)
from agents.modeler import Modeler

class Reviewer:
    def __init__(self, model_name: str = "gemini-2.5-flash"):
        self.client = genai.Client()
        self.model_name = model_name
        self.modeler = Modeler()

    def run_senior_associate(self, baseline_model: DCFModelOutput, 
                             reconciled_data: ReconciliationReport,
                             om_info: PropertyInfo,
                             assumptions: MarketAssumptions) -> FinalReviewReport:
        """
        Agent: The Senior Associate.
        Final sanity check. Runs "Stress Tests" (+5% vacancy).
        Generates summary and Confidence Score.
        """
        print("[Senior Associate] Running Stress Tests & Final Review...")
        
        # Run Stress Test: Vacancy + 5%
        stressed_reconciled = reconciled_data.model_copy()
        stressed_reconciled.agreed_occupancy_rate = max(0.0, reconciled_data.agreed_occupancy_rate - 0.05)
        
        stressed_model = self.modeler.run_excel_architect(stressed_reconciled, assumptions)
        
        prompt = f"""
        You are a cautious, detail-oriented Senior Associate in a Real Estate Private Equity firm.
        You need to review the baseline financial model, the stress test results, and the original reconciliation report from the Auditor.
        
        ---- Baseline Model Output ----
        {baseline_model.model_dump_json(indent=2)}
        
        ---- Stressed Model Output (-5% Occupancy) ----
        {stressed_model.model_dump_json(indent=2)}
        
        ---- Auditor Reconciliation ----
        {reconciled_data.model_dump_json(indent=2)}
        
        Instructions:
        1. Summarize the sensitivity of the model to the stress test (how much did Equity Multiple drop?).
        2. Assign a `confidence_score` between 0.0 (terrible data/highly sensitive) and 1.0 (perfect data/strong returns).
           - If `reconciled_data.is_reconciled` is false, confidence is low (< 0.5).
           - Base the score on the number/severity of discrepancies and the resilience of the cash flow.
        3. Provide a narrative `summary` combining the auditor's findings and the model's resilience.
        4. Populate `stress_tests` with the scenario we ran ("Baseline + 5% Vacancy").
        """
        
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": FinalReviewReport,
                "temperature": 0.0,
            },
        )
        
        try:
            report = FinalReviewReport.model_validate_json(response.text)
            # Ensure the baseline model is attached
            report.baseline_model = baseline_model
            return report
        except ValidationError as e:
            print(f"[Senior Associate] Error validating JSON: {e}")
            raise e
