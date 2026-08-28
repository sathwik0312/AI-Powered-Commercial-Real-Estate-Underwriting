from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date

# ---------------------------------------------------------
# Rent Roll Models
# ---------------------------------------------------------
class LeaseUnit(BaseModel):
    unit_number: str = Field(description="The unit number or identifier (e.g., '101' or 'A-2')")
    tenant_name: Optional[str] = Field(None, description="The name of the tenant occupying the unit, if specified")
    lease_start: Optional[date] = Field(None, description="The start date of the lease")
    lease_end: Optional[date] = Field(None, description="The expiration date of the lease")
    current_rent: float = Field(description="The current monthly rent for the unit")
    market_rent: Optional[float] = Field(None, description="The prevailing or market monthly rent if listed")
    square_feet: Optional[float] = Field(None, description="The rentable square footage of the unit")
    status: str = Field(description="The status of the unit, usually 'Occupied' or 'Vacant'")

class RentRollData(BaseModel):
    units: List[LeaseUnit] = Field(description="The list of all units in the rent roll")
    total_occupied: int = Field(description="Total number of occupied units")
    total_vacant: int = Field(description="Total number of vacant units")
    total_monthly_rent: float = Field(description="Sum of all current monthly rents from occupied units")
    total_gross_potential_rent: float = Field(description="The sum of all current rents PLUS the estimated Market Rent for any vacant units. This is the true potential income if the building was 100% occupied.")

# ---------------------------------------------------------
# OM Models
# ---------------------------------------------------------
class MarketAssumptions(BaseModel):
    expense_growth_rate: float = Field(description="Annual percentage growth rate for expenses (e.g. 0.03 for 3%)")
    rent_growth_rate: float = Field(description="Annual percentage growth rate for rents (e.g. 0.04 for 4%)")
    terminal_cap_rate: float = Field(description="The assumed capitalization rate at the end of the holding period")
    discount_rate: float = Field(description="The discount rate or target IRR used for present value calculations")

class PropertyInfo(BaseModel):
    property_name: str = Field(description="Name of the property")
    year_built: int = Field(description="The year the property was built or its age")
    total_units: int = Field(description="Total number of units stated in the OM")
    stated_occupancy_rate: float = Field(description="The occupancy rate explicitly stated in the OM (e.g., 0.95 for 95%)")
    tax_info: str = Field(description="Summary of property taxes or history")
    capex_history: str = Field(description="Summary of historical Capital Expenditures or recent renovations")

class OMData(BaseModel):
    property_info: PropertyInfo
    assumptions: MarketAssumptions

# ---------------------------------------------------------
# Reconciliation & DCF Models
# ---------------------------------------------------------
class Discrepancy(BaseModel):
    field: str = Field(description="The field where a discrepancy was found (e.g., 'total_units' or 'occupancy_rate')")
    om_value: str = Field(description="The value stated in the OM")
    rent_roll_value: str = Field(description="The value derived from the raw Rent Roll data")
    severity: str = Field(description="Severity of the discrepancy: 'Low', 'Medium', or 'High'")
    description: str = Field(description="A brief explanation of the discrepancy")

class ReconciliationReport(BaseModel):
    is_reconciled: bool = Field(description="True if data is clean enough to model, False if there are critical discrepancies")
    discrepancies: List[Discrepancy] = Field(description="List of found discrepancies")
    agreed_total_units: int = Field(description="The reconciled or finalized number of units to use for modeling")
    agreed_occupancy_rate: float = Field(description="The reconciled occupancy rate to use for modeling")
    agreed_monthly_rent: float = Field(description="The reconciled current monthly rent from the rent roll")
    agreed_gross_potential_rent: float = Field(description="The reconciled Gross Potential Rent (Occupied Rent + Vacant Market Rent).")

class CashFlowYear(BaseModel):
    year: int
    gross_potential_income: float
    vacancy_loss: float
    effective_gross_income: float
    operating_expenses: float
    net_operating_income: float

class DCFModelOutput(BaseModel):
    cash_flows: List[CashFlowYear] = Field(description="10-year cash flow projections")
    unlevered_irr: float = Field(description="Calculated Unlevered Internal Rate of Return")
    equity_multiple: float = Field(description="Calculated Equity Multiple")
    terminal_value: float = Field(description="Property value at sale")

class StressTestResult(BaseModel):
    scenario_name: str
    adjusted_irr: float
    adjusted_equity_multiple: float
    notes: str

class FinalReviewReport(BaseModel):
    baseline_model: DCFModelOutput
    stress_tests: List[StressTestResult]
    confidence_score: float = Field(description="A score from 0.0 to 1.0 representing confidence in the model output given the data quality and assumptions")
    summary: str = Field(description="Narrative summary of the sensitivity analysis and data reliability")
