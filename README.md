# Acquios - Real Estate MAS
**AI-Powered Commercial Real Estate Underwriting**

Acquios is a prototype multi-agent pipeline built on the Google Gen AI SDK (Gemini 2.5 Flash on Vertex AI). It takes an Offering Memorandum (PDF) and a Rent Roll (`.xlsx`), extracts the key data, checks the two documents against each other, and builds a simplified 10-year cash flow projection.

> **Prototype only.** The return metrics use placeholder deal terms, not the property's real price or financing. See [Known Limitations](#known-limitations) before relying on any number.

## 🏗️ Architecture
Six pipeline roles, four of which call Gemini. The other two are plain Python.

```mermaid
flowchart LR
    OM[/"Offering Memorandum (PDF)"/] --> O["Orchestrator<br/>Analyst Manager"]
    RR[/"Rent Roll (Excel)"/] --> O

    subgraph P["Parallel threads"]
        E1["OM Extractor<br/>pdfplumber + Gemini"]
        E2["Rent Roll Extractor<br/>pandas + Gemini"]
    end

    O --> E1
    O --> E2
    E1 -->|"OM data (JSON)"| A["Auditor / Reconciler<br/>Gemini"]
    E2 -->|"Rent Roll data (JSON)"| A

    A --> D{"Reconciled?"}
    D -->|"No: pipeline halts"| U(["User sees discrepancies<br/>High / Medium / Low"])
    D -->|Yes| M["DCF Modeler<br/>fixed formulas, no LLM"]
    M -->|"Baseline 10-year projection"| R["Reviewer<br/>Gemini"]
    M -->|"Stress test: occupancy down 5 points"| R
    R --> F[/"Summary + Confidence Score"/]
```

**The Agents:**
1. **Analyst Manager (Orchestrator)**: Plain Python. Runs the two extractors in parallel threads and waits for both.
2. **Rent Roll Specialist (Extractor A)**: Gemini. Extracts units, tenants, lease dates, rents and occupancy from the Excel file, estimates market rent for vacant units, and totals the rents.
3. **OM Specialist (Extractor B)**: Gemini. Extracts growth rates, terminal cap rate, discount rate, year built, unit count, stated occupancy, tax information and CapEx history from the PDF. It is told to use 3% for rent or expense growth when the OM gives no rate.
4. **Auditor (Reconciler)**: Gemini. Compares the OM's unit count and occupancy with the Rent Roll, and rates each discrepancy Low, Medium or High. If it judges the data unreconciled, the pipeline stops and no model is built.
5. **Excel Architect (Modeler)**: Plain Python, no LLM. Projects gross potential income, vacancy loss, effective gross income, operating expenses and NOI for 10 years, then computes terminal value, equity multiple and IRR. It runs twice: once as a baseline and once with occupancy lowered by 5 percentage points.
6. **Senior Associate (Reviewer)**: Gemini. Compares the baseline and stressed results, writes a summary, and gives a confidence score (0–1, shown as 0–100 in the UI). The score is an AI estimate, not a calculation.

**Infrastructure:**
* **Backend:** Python + FastAPI, with live per-agent progress streamed over server-sent events
* **Frontend:** React + Vite + plain CSS, with Excel export of the baseline cash flows
* **Data parsing:** `pandas` and `pdfplumber`
* **Request limits:** per-IP rate limit, concurrent-run cap, upload size cap, file-type checks and per-stage timeouts

## Known Limitations
* **Placeholder deal terms:** the purchase price is hardcoded at $10,000,000 with 30% equity. The OM's asking price is not used.
* **IRR and equity multiple are not reliable:** both treat the 30% equity amount as the whole investment but leave out debt service and loan payoff, which overstates returns relative to the assumed price. The "Unlevered IRR" label is therefore not accurate.
* **Estimated expenses:** Year 1 operating expenses are assumed to be 40% of effective gross income. The OM's expense figures are not used.
* **No present value:** the discount rate is extracted, but no NPV is calculated.
* **AI-calculated inputs:** Gemini, not code, totals the rent roll and sets the Auditor's agreed figures, so check them against the source.
* **Input limits:** only the first 30,000 characters of each document are sent to Gemini. PDFs need a text layer, as there is no OCR.

## 🚀 How to Run Locally

### 1. Prerequisites
You need Python 3.11+, [`uv`](https://docs.astral.sh/uv/), Node.js 20.19+ (or 22.12+) with `npm`, and a GCP service-account key with Vertex AI access.

1. Clone the project and navigate to the directory.
2. Create your `.env` file:
   ```bash
   cp .env.example .env
   ```
3. Edit `.env`: set `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`, and point `GOOGLE_APPLICATION_CREDENTIALS` at the key's path on your machine. The example value is the path used inside Docker.

### 2. Start the FastAPI Backend
The backend uses FastAPI on port 8000 to run the pipeline.
```bash
uv run python api.py
```

### 3. Start the React Frontend
Open a new terminal session, navigate into `frontend`, and start Vite.
```bash
cd frontend
npm install
npm run dev
```

### 4. Use the App
Open `http://localhost:5173` in your browser, then either:
* Click **Run Sample Deal** or **Run Discrepancy Demo** to use the bundled synthetic documents.
* Upload your own Offering Memorandum (`.pdf`) and Rent Roll (`.xlsx`), then click **Generate DCF Model**.

## 🐳 Run with Docker
With `.env` set up as above, add the key's path on your machine to it:
```bash
GCP_KEY_PATH=/absolute/path/to/service-account.json
```
Then start both services:
```bash
docker compose up --build
```
The app runs at `http://localhost:3002` and the API at `http://localhost:8002`.
