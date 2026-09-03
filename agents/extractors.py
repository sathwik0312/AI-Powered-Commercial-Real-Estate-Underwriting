import os
import pandas as pd
import pdfplumber
from google import genai
from pydantic import ValidationError

from agents.models import RentRollData, OMData
from agents.timeouts import run_with_timeout, PARSE_TIMEOUT_SECONDS, AGENT_TIMEOUT_SECONDS

class Extractors:
    def __init__(self, model_name: str = "gemini-2.5-flash"):
        self.client = genai.Client()
        self.model_name = model_name

    def parse_excel_to_string(self, file_path: str) -> str:
        """Helper to convert excel rent roll into a csv-like string for the LLM."""
        try:
            df = pd.read_excel(file_path)
            return df.to_csv(index=False)
        except Exception as e:
            print(f"[Agent A] Error reading rent roll file: {e}")
            raise e

    def parse_pdf_to_string(self, file_path: str) -> str:
        """Helper to extract raw text from OM PDF."""
        text = ""
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            print(f"[Agent B] Error reading OM file: {e}")
            raise e
        return text

    def run_rent_roll_specialist(self, file_path: str) -> RentRollData:
        """
        Agent A: Rent Roll Specialist.
        Extracts unit numbers, lease terms, current rents, and expiration dates.
        Handles messy table structures.
        """
        print(f"[Agent A] Reading Rent Roll: {file_path}")
        raw_text = run_with_timeout(
            self.parse_excel_to_string, file_path,
            timeout=PARSE_TIMEOUT_SECONDS, label="Rent Roll parsing",
        )
        
        prompt = f"""
        You are a highly skilled commercial real estate Rent Roll Specialist.
        Your job is to parse the messy Excel/CSV data provided below into a structured Rent Roll Data format.
        Focus on extracting the unit numbers, tenant names, lease terms (start/end), rent figures, and occupancy status.
        
        CRITICAL MATH INSTRUCTIONS:
        1. Calculate `total_occupied` and `total_vacant` units.
        2. Calculate `total_monthly_rent` by summing only the actual rent being paid by occupied units.
        3. Determine the 'Market Rent' for any vacant unit. If not listed explicitly, look at the rent of an occupied unit with the same SqFt and assume that is the Market Rent.
        4. Calculate `total_gross_potential_rent` by summing the actual rent of occupied units PLUS the estimated Market Rent of the vacant units.
        
        Raw Data:
        {raw_text[:30000]} # Truncate if too large, in a real system we'd chunk it.
        """
        
        response = run_with_timeout(
            self.client.models.generate_content,
            timeout=AGENT_TIMEOUT_SECONDS, label="Rent Roll Specialist",
            model=self.model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": RentRollData,
                "temperature": 0.0,
            },
        )
        
        try:
            return RentRollData.model_validate_json(response.text)
        except ValidationError as e:
            print(f"[Agent A] Error validating JSON: {e}")
            raise e

    def run_om_specialist(self, file_path: str) -> OMData:
        """
        Agent B: OM Specialist.
        Extracts the "Story"—market assumptions, tax info, property age, and CapEx history.
        """
        print(f"[Agent B] Reading Offering Memorandum: {file_path}")
        raw_text = run_with_timeout(
            self.parse_pdf_to_string, file_path,
            timeout=PARSE_TIMEOUT_SECONDS, label="OM parsing",
        )
        
        prompt = f"""
        You are an expert Commercial Real Estate Offering Memorandum (OM) Specialist.
        Your job is to extract the "Story" from the OM document text provided below.
        Identify market assumptions (expense growth, rent growth, terminal cap rate, discount rate).
        
        IMPORTANT DEFAULT ASSUMPTIONS: If the OM does not explicitly state a 'Rent Growth Rate' or 'Expense Growth Rate', you MUST return standard market conditions (e.g., 0.03 or 3% for rent growth, and 0.03 or 3% for expense growth) so the modeling isn't entirely flat. Do not return 0 unless explicitly forecast as 0.
        
        Also extract property information including name, year built, total units, stated occupancy rate, tax information, and CapEx history.
        
        OM Text:
        {raw_text[:30000]} # Truncate if too large
        """
        
        response = run_with_timeout(
            self.client.models.generate_content,
            timeout=AGENT_TIMEOUT_SECONDS, label="OM Specialist",
            model=self.model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": OMData,
                "temperature": 0.0,
            },
        )
        
        try:
            return OMData.model_validate_json(response.text)
        except ValidationError as e:
            print(f"[Agent B] Error validating JSON: {e}")
            raise e
