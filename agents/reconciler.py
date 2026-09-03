from typing import Tuple
from google import genai
from pydantic import ValidationError

from agents.models import RentRollData, OMData, ReconciliationReport
from agents.timeouts import run_with_timeout, AGENT_TIMEOUT_SECONDS

class Reconciler:
    def __init__(self, model_name: str = "gemini-2.5-flash"):
        self.client = genai.Client()
        self.model_name = model_name

    def run_auditor(self, rent_roll: RentRollData, om: OMData) -> ReconciliationReport:
        """
        Agent: The Auditor.
        Compares the Rent Roll extraction against the OM summaries.
        Flags discrepancies (e.g., OM says '95% occupancy' but Rent Roll shows 10 vacant out of 50).
        """
        print("[Auditor] Reconciling Rent Roll and OM Data...")
        
        prompt = f"""
        You are a highly analytical AI Compliance Auditor for Commercial Real Estate.
        Your job is to compare the extracted facts from an Offering Memorandum (OM) against the actual data calculated from the Rent Roll.
        
        ---- OM Data ----
        {om.model_dump_json(indent=2)}
        
        ---- Rent Roll Data ----
        {rent_roll.model_dump_json(indent=2)}
        
        Instructions:
        1. Compare `om.property_info.total_units` against the sum of `rent_roll.total_occupied` + `rent_roll.total_vacant`.
        2. Compare `om.property_info.stated_occupancy_rate` against the actual occupancy rate derived from the Rent Roll (occupied / total).
        3. Identify any major discrepancies. If differences are minor (e.g., rounding errors or 1 unit difference), note them but they might be low severity. If differences are large, severity is High.
        4. Decide on the final, agreed-upon values for modeling purposes:
           - Set agreed_total_units
           - Set agreed_occupancy_rate
           - Set agreed_monthly_rent (`total_monthly_rent`)
           - Set agreed_gross_potential_rent (`total_gross_potential_rent`)
        5. If the discrepancy is too high, set `is_reconciled` to false.
        """
        
        response = run_with_timeout(
            self.client.models.generate_content,
            timeout=AGENT_TIMEOUT_SECONDS, label="Auditor",
            model=self.model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": ReconciliationReport,
                "temperature": 0.0,
            },
        )
        
        try:
            return ReconciliationReport.model_validate_json(response.text)
        except ValidationError as e:
            print(f"[Auditor] Error validating JSON: {e}")
            raise e
