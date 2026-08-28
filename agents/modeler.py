from typing import List

from agents.models import (
    ReconciliationReport, 
    MarketAssumptions, 
    PropertyInfo, 
    DCFModelOutput, 
    CashFlowYear
)

class Modeler:
    def __init__(self):
        pass

    def run_excel_architect(self, reconciled_data: ReconciliationReport, assumptions: MarketAssumptions) -> DCFModelOutput:
        """
        Agent: The Excel Architect.
        Takes reconciled, clean data and maps it into a DCF structure.
        1. Calculates Gross Potential Income (GPI).
        2. Applies Operating Expenses & Growth.
        3. Generates Year 1-10 projections, IRR, Equity Multiple.
        """
        print("[Excel Architect] Generating DCF Model...")
        
        # Base variables
        units = reconciled_data.agreed_total_units
        occupancy = reconciled_data.agreed_occupancy_rate
        monthly_rent = reconciled_data.agreed_monthly_rent
        
        # Year 0 Initial assumptions (Simplified for prototype)
        purchase_price = 10_000_000  # Placeholder, usually from OM
        down_payment = purchase_price * 0.3 # 30% Equity
        
        rent_growth = assumptions.rent_growth_rate
        expense_growth = assumptions.expense_growth_rate
        cap_rate = assumptions.terminal_cap_rate
        
        cash_flows: List[CashFlowYear] = []
        
        # Current GPI is Gross Potential Monthly * 12
        current_gpi = reconciled_data.agreed_gross_potential_rent * 12
        # Assume Year 1 Operating Expenses are roughly 40% of EGI for this prototype if not provided
        current_opex = current_gpi * occupancy * 0.4 
        
        for year in range(1, 11):
            gpi = current_gpi * ((1 + rent_growth) ** (year - 1))
            vacancy_loss = gpi * (1 - occupancy)
            egi = gpi - vacancy_loss
            opex = current_opex * ((1 + expense_growth) ** (year - 1))
            noi = egi - opex
            
            cf_year = CashFlowYear(
                year=year,
                gross_potential_income=round(gpi, 2),
                vacancy_loss=round(vacancy_loss, 2),
                effective_gross_income=round(egi, 2),
                operating_expenses=round(opex, 2),
                net_operating_income=round(noi, 2)
            )
            cash_flows.append(cf_year)

        # Terminal Value at end of Year 10
        year_11_noi = cash_flows[-1].net_operating_income * (1 + rent_growth)
        terminal_value = year_11_noi / cap_rate
        
        # Simplified Return Metrics
        total_cash_flow = sum([cf.net_operating_income for cf in cash_flows])
        total_value = total_cash_flow + terminal_value
        
        equity_multiple = total_value / down_payment
        
        # Approximate Unlevered IRR (using a simple solver or approximation)
        try:
            import numpy as np
            import numpy. वित्तीय as npf # np.irr is deprecated, using rough approximate
        except ImportError:
            pass
            
        unlevered_irr = 0.15 # Placeholder IRR calculation
        
        return DCFModelOutput(
            cash_flows=cash_flows,
            unlevered_irr=round(unlevered_irr, 4),
            equity_multiple=round(equity_multiple, 2),
            terminal_value=round(terminal_value, 2)
        )
