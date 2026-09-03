import concurrent.futures
from typing import Tuple

from agents.extractors import Extractors
from agents.models import RentRollData, OMData
from agents.timeouts import StageTimeoutError, ORCHESTRATOR_TIMEOUT_SECONDS

class Orchestrator:
    def __init__(self, model_name: str = "gemini-2.5-flash"):
        self.extractors = Extractors(model_name=model_name)

    def process_property_files(self, rent_roll_path: str, om_path: str) -> Tuple[RentRollData, OMData]:
        """
        Agent: The Analyst Manager.
        Receives raw files, splits processing into two parallel tracks (Rent Roll and OM),
        and waits for both to finish.
        """
        print("[Analyst Manager] Received files. Delegating to Specialists...")

        # We use ThreadPoolExecutor to act as 'ParallelAgents'
        # running the Agent A and Agent B flows simultaneously.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            future_rr = executor.submit(self.extractors.run_rent_roll_specialist, rent_roll_path)
            future_om = executor.submit(self.extractors.run_om_specialist, om_path)

            try:
                rent_roll_data = future_rr.result(timeout=ORCHESTRATOR_TIMEOUT_SECONDS)
                om_data = future_om.result(timeout=ORCHESTRATOR_TIMEOUT_SECONDS)
            except concurrent.futures.TimeoutError:
                raise StageTimeoutError(
                    f"Analyst Manager timed out after {ORCHESTRATOR_TIMEOUT_SECONDS}s waiting on Specialists"
                )

        print("[Analyst Manager] Both Specialists have completed their tasks.")
        return rent_roll_data, om_data
