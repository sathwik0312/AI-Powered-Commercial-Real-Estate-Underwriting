# Acquios - Real Estate MAS
**AI-Powered Commercial Real Estate Underwriting**

Acquios is a prototype Multi-Agent System (MAS) built on the Google Agent Development Kit (ADK) that automates the extraction, reconciliation, and financial modeling of unstructured real estate data. It transforms messy Offering Memorandums (PDF) and Rent Rolls (Excel/CSV) into verifiable 10-year Discounted Cash Flow (DCF) models using Generative AI. 

## 🏗️ Architecture
The system employs a multi-agent orchestrated pipeline architecture.

![Architecture diagram: the Orchestrator runs OM and Rent Roll Extractors in parallel, feeding the Auditor, then the DCF Modeler and the Reviewer, which stress-tests vacancy](docs/architecture.png)

**The Agents:**
1. **Analyst Manager (Orchestrator)**: Controls the pipeline, receiving the file uploads and determining delegation in parallel threads.
2. **Rent Roll Specialist (Extractor A)**: Extracts raw data from Excel (Tenant Names, Expirations, Occupied Rent, and Market Rent for vacant units).
3. **OM Specialist (Extractor B)**: Extracts the narrative facts from PDFs (Market Assumptions, Pro-Forma Expenses, Year Built, Property Size).
4. **Auditor (Reconciler)**: Your **AI Compliance Check**. It actively compares the extracted OM claims against the actual math extracted from the Rent Roll to flag discrepancies. If discrepancies are too severe, it halts the pipeline to prevent bad underwriting.
5. **Excel Architect (Modeler)**: A deterministic mathematical modeler that calculates the authentic 10-year DCF (Gross Potential Revenue, Effective Gross Income, NOI) and computes the derived Equity Multiple and Unlevered IRR based on Auditor-approved numbers.
6. **Senior Associate (Reviewer)**: Analyzes the final model, runs vacancy stress tests, and returns a final 1-100 Confidence Score based on the deal's risk profile. 

**Infrastructure:**
* **Backend:** Python + FastAPI + Google GenAI + ADK workflow architecture
* **Frontend:** React + Vite + Pure Vanilla CSS (Glassmorphism dark theme)
* **Data parsing:** `pandas` and `pdfplumber`

## 🚀 How to Run Locally

### 1. Prerequisites
You need the python package manager `uv` and Node `npm` installed. You must also provide a GCP service-account key with Vertex AI access.

1. Clone the project and navigate to the directory.
2. Create your `.env` file based on `.env.example`:
   ```bash
   cp .env.example .env
   # Edit .env: point GOOGLE_APPLICATION_CREDENTIALS at your service-account JSON,
   # and set GOOGLE_CLOUD_PROJECT / GOOGLE_CLOUD_LOCATION for your GCP project.
   ```

### 2. Start the FastAPI Backend
The backend uses FastAPI on port 8000 to manage the multi-agent AI pipeline.
```bash
uv run python api.py
```

### 3. Start the React Frontend
Open a new terminal session, navigate into `/frontend`, and start Vite.
```bash
cd frontend
npm install
npm run dev
```

### 4. Use the App
Open `http://localhost:5173` in your browser.
Drag your `Offering Memoranda.pdf` into the OM dropzone, and your `Rent Roll.xlsx` into the Rent Roll dropzone, and click **Generate DCF Model**!
