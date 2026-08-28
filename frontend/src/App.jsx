import React, { useState } from 'react';
import { UploadCloud, FileText, FileSpreadsheet, Activity, CheckCircle, AlertTriangle, XCircle, TrendingUp, Download } from 'lucide-react';
import * as XLSX from 'xlsx';
import './index.css';

function App() {
  const [omFile, setOmFile] = useState(null);
  const [rrFile, setRrFile] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  const downloadExcel = () => {
    if (!results?.baseline_model?.cash_flows) return;

    const rows = results.baseline_model.cash_flows.map((cf) => ({
      'Year': `Year ${cf.year}`,
      'Gross Potential Income': Math.round(cf.gross_potential_income),
      'Effective Gross Income': Math.round(cf.effective_gross_income),
      'Operating Expenses': Math.round(cf.operating_expenses),
      'Net Operating Income': Math.round(cf.net_operating_income),
    }));

    const totalNOI = results.baseline_model.cash_flows.reduce((sum, cf) => sum + cf.net_operating_income, 0);
    rows.push({
      'Year': 'Total NOI (10-Year)',
      'Gross Potential Income': '',
      'Effective Gross Income': '',
      'Operating Expenses': '',
      'Net Operating Income': Math.round(totalNOI),
    });

    const ws = XLSX.utils.json_to_sheet(rows);
    ws['!cols'] = [
      { wch: 20 }, { wch: 22 }, { wch: 22 }, { wch: 20 }, { wch: 20 },
    ];
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'DCF Model');
    XLSX.writeFile(wb, `${results.om_property_name || 'DCF'}_10yr_model.xlsx`);
  };

  const handleFileDrop = (e, setter) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setter(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e, setter) => {
    if (e.target.files && e.target.files[0]) {
      setter(e.target.files[0]);
    }
  };

  const processAnalysis = async () => {
    if (!omFile || !rrFile) {
      setError("Please upload both Offering Memorandum and Rent Roll files.");
      return;
    }
    
    setIsLoading(true);
    setError(null);
    setResults(null);

    const formData = new FormData();
    formData.append("om_file", omFile);
    formData.append("rr_file", rrFile);

    try {
      const res = await fetch('http://localhost:8000/api/analyze', {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        const errObj = await res.json();
        throw new Error(errObj.detail || "Failed to analyze documents");
      }

      const data = await res.json();
      setResults(data);
    } catch (err) {
      console.error(err);
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="app-container">
      <header className="header">
        <h1>AI-Powered Commercial Real Estate Underwriting</h1>
      </header>

      {!results && (
        <section className="glass-panel card-body">
          <div className="upload-grid">
            {/* OM Uploader */}
            <div 
              className={`dropzone ${omFile ? 'has-file' : ''}`}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => handleFileDrop(e, setOmFile)}
            >
              <input 
                type="file" 
                className="file-input" 
                accept=".pdf,.txt"
                onChange={(e) => handleFileChange(e, setOmFile)}
              />
              <FileText size={48} className="dropzone-icon" />
              {omFile ? (
                <div className="file-name">{omFile.name}</div>
              ) : (
                <>
                  <h3>Offering Memorandum</h3>
                  <p>Drag & drop PDF or click to browse</p>
                </>
              )}
            </div>

            {/* RR Uploader */}
            <div 
              className={`dropzone ${rrFile ? 'has-file' : ''}`}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => handleFileDrop(e, setRrFile)}
            >
              <input 
                type="file" 
                className="file-input" 
                accept=".xlsx,.csv"
                onChange={(e) => handleFileChange(e, setRrFile)}
              />
              <FileSpreadsheet size={48} className="dropzone-icon" />
              {rrFile ? (
                <div className="file-name">{rrFile.name}</div>
              ) : (
                <>
                  <h3>Rent Roll</h3>
                  <p>Drag & drop Excel/CSV or click to browse</p>
                </>
              )}
            </div>
          </div>

          {error && (
            <div className="status-banner error" style={{marginTop: '1.5rem'}}>
              <AlertTriangle size={20} />
              <span>{error}</span>
            </div>
          )}

          <div className="action-bar">
            <button 
              className="btn btn-primary" 
              onClick={processAnalysis}
              disabled={isLoading || !omFile || !rrFile}
            >
              {isLoading ? (
                <><div className="loader"></div> Processing AI Underwriting...</>
              ) : (
                <><Activity size={18} /> Generate DCF Model</>
              )}
            </button>
          </div>
        </section>
      )}

      {/* Results Dashboard */}
      {results && (
        <div className="dashboard">
          
          <div className="action-bar" style={{justifyContent: 'flex-start', marginBottom: '1rem'}}>
             <button className="btn" onClick={() => setResults(null)}>← Analyze New Deal</button>
          </div>

          <div className={`status-banner ${results.is_reconciled ? 'success' : 'error'}`}>
            {results.is_reconciled ? <CheckCircle size={24} /> : <XCircle size={24} />}
            <div>
              <strong>{results.is_reconciled ? "Verification Passed" : "Data Discrepancy Alert"}</strong>
              <div style={{fontSize: '0.9rem', opacity: 0.8, marginTop: '0.2rem'}}>
                {results.is_reconciled ? "OM and Rent Roll data align correctly." : "The Auditor AI intercepted fundamentally mismatched data. Modeling halted."}
              </div>
            </div>
          </div>

          <div className="dashboard-grid">
            {/* Left Column - Auditor Stats */}
            <div className="glass-panel">
              <div className="card-header">
                <Activity size={20} className="text-muted" />
                <h3>Auditor Extraction summary</h3>
              </div>
              <div className="card-body">
                <div className="stat-row">
                  <span className="stat-label">Property Name</span>
                  <span className="stat-value">{results.om_property_name}</span>
                </div>
                <div className="stat-row">
                  <span className="stat-label">Stated Occupancy (OM)</span>
                  <span className="stat-value">{(results.om_stated_occupancy * 100).toFixed(1)}%</span>
                </div>
                <div className="stat-row">
                  <span className="stat-label">Actual Units (Rent Roll)</span>
                  <span className="stat-value">{results.rent_roll_total_units}</span>
                </div>
                <div className="stat-row">
                  <span className="stat-label">Occupied Revenue (Actual)</span>
                  <span className="stat-value">${results.rent_roll_monthly_rent.toLocaleString()} /mo</span>
                </div>
                <div className="stat-row">
                  <span className="stat-label">Gross Potential (100% Occ)</span>
                  <span className="stat-value" style={{color: 'var(--success)'}}>${results.rent_roll_gross_potential_rent.toLocaleString()} /mo</span>
                </div>

                <div style={{marginTop: '2rem'}}>
                  <h4 style={{marginBottom: '1rem', color: 'var(--text-muted)'}}>Discrepancies Found</h4>
                  {results.discrepancies.length === 0 ? (
                    <p>No discrepancies detected.</p>
                  ) : (
                    results.discrepancies.map((d, idx) => (
                      <div key={idx} className="discrepancy-item" data-severity={d.severity}>
                        <div className="disc-title">
                          <span className="highlight-text">{d.field}</span>
                          <span className={`disc-badge ${d.severity.toLowerCase()}`}>{d.severity}</span>
                        </div>
                        <div className="disc-detail">
                           {d.description || `OM stated '${d.om_value}', whereas Rent Roll showed '${d.rent_roll_value}'.`}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            {/* Right Column - Financial Model & Reviewer */}
            <div className="glass-panel" style={{ opacity: results.is_reconciled ? 1 : 0.5, pointerEvents: results.is_reconciled ? 'auto' : 'none' }}>
              <div className="card-header">
                <TrendingUp size={20} className="text-muted" />
                <h3>Financial Model & Senior Review</h3>
              </div>
              <div className="card-body">
                
                {results.is_reconciled && results.baseline_model ? (
                  <>
                    <div className="returns-grid">
                      <div className="return-metric">
                        <div className="rm-label">Unlevered IRR</div>
                        <div className="rm-value">{(results.baseline_model.unlevered_irr * 100).toFixed(1)}%</div>
                      </div>
                      <div className="return-metric">
                        <div className="rm-label">Equity Multiple</div>
                        <div className="rm-value">{results.baseline_model.equity_multiple.toFixed(2)}x</div>
                      </div>
                      <div className="return-metric">
                        <div className="rm-label">Terminal Value</div>
                        <div className="rm-value">${(results.baseline_model.terminal_value / 1000000).toFixed(2)}M</div>
                      </div>
                    </div>

                    <div className="table-container" style={{marginTop: '2rem', marginBottom: '2rem'}}>
                      <table>
                        <thead>
                          <tr>
                            <th>Year</th>
                            <th>Gross Potential Income</th>
                            <th>Effective Gross Income</th>
                            <th>Operating Expenses</th>
                            <th>Net Operating Income</th>
                          </tr>
                        </thead>
                        <tbody>
                          {results.baseline_model.cash_flows.map((cf) => (
                            <tr key={cf.year}>
                              <td>Yr {cf.year}</td>
                              <td>${cf.gross_potential_income.toLocaleString(undefined, {maximumFractionDigits:0})}</td>
                              <td>${cf.effective_gross_income.toLocaleString(undefined, {maximumFractionDigits:0})}</td>
                              <td>${cf.operating_expenses.toLocaleString(undefined, {maximumFractionDigits:0})}</td>
                              <td style={{color: 'var(--success)'}}>${cf.net_operating_income.toLocaleString(undefined, {maximumFractionDigits:0})}</td>
                            </tr>
                          ))}
                          <tr style={{borderTop: '2px solid var(--border-subtle)', fontWeight: 700}}>
                            <td colSpan={4} style={{textAlign: 'right', paddingRight: '1rem'}}>Total NOI (10-Year)</td>
                            <td style={{color: 'var(--success)'}}>
                              ${results.baseline_model.cash_flows.reduce((sum, cf) => sum + cf.net_operating_income, 0).toLocaleString(undefined, {maximumFractionDigits: 0})}
                            </td>
                          </tr>
                        </tbody>
                      </table>
                      <div style={{textAlign: 'center', padding: '0.5rem', fontSize:'0.8rem', color: 'var(--text-muted)'}}>
                        10-Year Discounted Cash Flow Projection
                      </div>
                      <div style={{textAlign: 'center', marginTop: '0.5rem'}}>
                        <button className="btn" onClick={downloadExcel} style={{fontSize: '0.85rem', padding: '0.5rem 1.2rem'}}>
                          <Download size={16} /> Download as Excel
                        </button>
                      </div>
                    </div>

                    {/* Reviewer Section */}
                    <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '2rem', display: 'flex', gap:'2rem', alignItems: 'center'}}>
                      <div className="confidence-container" style={{flex: '0 0 150px', marginTop: 0}}>
                        <svg viewBox="0 0 36 36" className="circular-chart">
                          <path className="circle-bg"
                            d="M18 2.0845
                              a 15.9155 15.9155 0 0 1 0 31.831
                              a 15.9155 15.9155 0 0 1 0 -31.831"
                          />
                          <path className="circle"
                            strokeDasharray={`${results.confidence_score * 100}, 100`}
                            d="M18 2.0845
                              a 15.9155 15.9155 0 0 1 0 31.831
                              a 15.9155 15.9155 0 0 1 0 -31.831"
                          />
                          <text x="18" y="20.35" className="percentage">{(results.confidence_score * 100).toFixed(0)}</text>
                        </svg>
                        <div style={{marginTop:'0.5rem', fontSize:'0.85rem', fontWeight:600}}>AI Confidence Score</div>
                      </div>
                      
                      <div style={{flex: 1}}>
                        <h4 style={{marginBottom: '0.5rem'}}>Senior Associate Summary</h4>
                        <p style={{fontSize: '0.9rem', lineHeight: 1.6}}>{results.reviewer_summary}</p>
                        
                        {results.stress_test && (
                           <div style={{marginTop: '1rem', background: 'var(--bg-input)', padding:'1rem', borderRadius: '8px', fontSize: '0.85rem'}}>
                             <strong style={{color: 'var(--warning)'}}>Stress Test Executed: </strong> {results.stress_test.scenario_name}<br/>
                             <span style={{color:'var(--text-muted)'}}>{results.stress_test.notes}</span>
                           </div>
                        )}
                      </div>
                    </div>
                  </>
                ) : (
                  <div style={{padding: '3rem', textAlign: 'center', color: 'var(--text-muted)'}}>
                    <AlertTriangle size={32} style={{margin: '0 auto 1rem', opacity: 0.5}} />
                    <h3>Modeling Halted</h3>
                    <p>Financial model cannot be generated due to high severity data discrepancies.</p>
                  </div>
                )}
              </div>
            </div>

          </div>
        </div>
      )}
    </div>
  );
}

export default App;
