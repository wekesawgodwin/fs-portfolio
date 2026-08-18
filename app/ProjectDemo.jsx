"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { fallbackPortfolio } from "./data";
import { fileExtension } from "./documentText";

const RAG_UPLOAD_ACCEPT = ".txt,.md,.pdf";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "";

function Arrow({ diagonal = false }) {
  return <span aria-hidden="true">{diagonal ? "↗" : "→"}</span>;
}

function DemoTopbar({ project }) {
  return (
    <header className="demo-topbar">
      <Link className="demo-brand" href="/"><span className="demo-brand-mark" />GW.</Link>
      <div className="demo-project-name"><span>Interactive project</span><strong>{project.title}</strong></div>
      <div className="demo-top-actions"><Link href={`/projects/${project.slug}`}>Read case study</Link><Link href="/#work">Exit demo ×</Link></div>
    </header>
  );
}

function LineChart({ series, keys, labels }) {
  const width = 760;
  const height = 250;
  const allValues = series.flatMap((item) => keys.map((key) => Number(item[key])));
  const min = Math.min(...allValues) * 0.96;
  const max = Math.max(...allValues) * 1.04;
  const range = max - min || 1;
  const points = (key) => series.map((item, index) => {
    const x = (index / Math.max(series.length - 1, 1)) * width;
    const y = height - ((Number(item[key]) - min) / range) * height;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");

  return (
    <div className="demo-chart-wrap">
      <div className="demo-chart-legend">{keys.map((key, index) => <span key={key}><i className={`chart-color-${index}`} />{labels[index]}</span>)}</div>
      <svg className="demo-line-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${labels.join(" and ")} line chart`}>
        {[0, 1, 2, 3, 4].map((line) => <line key={line} x1="0" x2={width} y1={line * (height / 4)} y2={line * (height / 4)} />)}
        {keys.map((key, index) => <polyline key={key} className={`chart-line-${index}`} points={points(key)} />)}
      </svg>
      <div className="demo-chart-axis"><span>{series[0]?.label || series[0]?.date}</span><span>{series[Math.floor(series.length / 2)]?.label || series[Math.floor(series.length / 2)]?.date}</span><span>{series.at(-1)?.label || series.at(-1)?.date}</span></div>
    </div>
  );
}

function AttentionStrip({ weights }) {
  if (!weights?.length) return null;
  const max = Math.max(...weights, 1e-6);
  return (
    <div className="demo-card" style={{ padding: "1.25rem 1.5rem" }}>
      <div className="demo-section-title"><div><span>Model attention</span><h2>Last 30-day window</h2></div><p>Live pooling-layer attention over the days feeding the current forecast — uniform bars mean the model found no day more informative than another.</p></div>
      <div style={{ display: "flex", alignItems: "flex-end", gap: "3px", height: "56px" }}>
        {weights.map((weight, index) => (
          <div key={index} title={`Day ${index - weights.length + 1}: ${(weight * 100).toFixed(1)}%`} style={{ flex: 1, height: `${Math.max(8, (weight / max) * 100)}%`, background: "var(--accent, #7c8cff)", borderRadius: "2px", opacity: 0.55 + 0.45 * (weight / max) }} />
        ))}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: "0.4rem", fontSize: "0.72rem", opacity: 0.6 }}><span>30 days ago</span><span>most recent</span></div>
    </div>
  );
}

function DemoCard({ label, value, note, accent = false }) {
  return <article className={`demo-stat ${accent ? "demo-stat-accent" : ""}`}><span>{label}</span><strong>{value}</strong><p>{note}</p></article>;
}

function getSessionId() {
  if (typeof window === "undefined") return "server";
  const key = "rag-demo-session-id";
  let id = window.sessionStorage.getItem(key);
  if (!id) {
    id = (window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`);
    window.sessionStorage.setItem(key, id);
  }
  return id;
}

function RagDemo({ project }) {
  const questions = project.demo.questions;
  const initialAnswer = { ...questions[0], grounding: "supported" };
  const [selected, setSelected] = useState(initialAnswer);
  const [turns, setTurns] = useState([{ id: "initial", ...initialAnswer, pending: false }]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [uploads, setUploads] = useState([]);
  const [uploadStatus, setUploadStatus] = useState("");
  const [uploadError, setUploadError] = useState("");
  const threadEndRef = useRef(null);
  const turnSequence = useRef(1);
  const sessionId = useRef(null);
  if (sessionId.current === null) sessionId.current = getSessionId();

  async function answerQuestion(question) {
    if (!question.trim() || thinking) return;
    const turnId = `turn-${turnSequence.current}`;
    turnSequence.current += 1;
    setTurns((current) => [...current, { id: turnId, question: question.trim(), answer: "", sources: [], grounding: "pending", pending: true }]);
    setThinking(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/rag/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), session_id: sessionId.current }),
      });
      if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || "The RAG service did not respond.");
      const result = await response.json();
      setSelected(result);
      setTurns((current) => current.map((turn) => turn.id === turnId ? { ...turn, ...result, pending: false } : turn));
    } catch (error) {
      const failure = { answer: error.message || "The RAG service is temporarily unavailable.", sources: [], grounding: "unsupported" };
      setSelected({ question, ...failure });
      setTurns((current) => current.map((turn) => turn.id === turnId ? { ...turn, ...failure, pending: false } : turn));
    } finally {
      setThinking(false);
    }
  }

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns, thinking]);

  function submit(event) {
    event.preventDefault();
    if (!input.trim()) return;
    answerQuestion(input);
    setInput("");
  }

  async function indexReferences(event) {
    const files = [...(event.target.files || [])];
    if (!files.length) return;
    setUploadError("");
    setUploadStatus(`Indexing ${files.length} document${files.length > 1 ? "s" : ""}…`);
    const indexed = [];
    const failures = [];
    for (const file of files) {
      try {
        const body = new FormData();
        body.append("file", file);
        body.append("session_id", sessionId.current);
        const response = await fetch(`${API_BASE}/api/v1/rag/documents`, { method: "POST", body });
        if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || "Indexing failed.");
        const result = await response.json();
        indexed.push({ name: file.name, format: fileExtension(file.name).toUpperCase() || "DOC", chunks: result.chunks_indexed });
      } catch (error) {
        failures.push(`${file.name}: ${error.message || "Could not index this document."}`);
      }
    }
    if (indexed.length) setUploads((current) => [...current, ...indexed]);
    setUploadStatus(indexed.length ? `${indexed.length} document${indexed.length > 1 ? "s" : ""} embedded and indexed for this session.` : "");
    setUploadError(failures.join(" "));
    event.target.value = "";
  }

  return (
    <div className="rag-dashboard">
      <aside className="rag-library">
        <div className="demo-panel-title"><span>Document library</span><i>{String(project.demo.documents.length + uploads.length).padStart(2, "0")} indexed</i></div>
        <div className="rag-documents">
          {project.demo.documents.map((document) => <article key={document.name}><div className="doc-icon">TXT</div><div><strong>{document.topic}</strong><span>{document.name}</span><small>{document.chunks} chunks · ready</small></div></article>)}
          {uploads.map((document, index) => <article key={`${document.name}-${index}`}><div className="doc-icon uploaded">{document.format}</div><div><strong>Session reference</strong><span>{document.name}</span><small>{document.chunks} chunks · embedded &amp; indexed</small></div></article>)}
        </div>
        <label className="rag-upload">＋ Add documents<input type="file" multiple accept={RAG_UPLOAD_ACCEPT} onChange={indexReferences} /></label>
        <p className="rag-upload-note">PDF, Markdown, and plain text. Chunks are embedded with the same local sentence-transformer as the sample docs and scoped to this browser session.</p>
        {uploadStatus && <p className="rag-upload-status" role="status">{uploadStatus}</p>}
        {uploadError && <p className="rag-upload-error" role="alert">{uploadError}</p>}
        <div className="rag-system"><span>Retrieval system</span><p><i /> all-MiniLM-L6-v2 embeddings</p><p><i /> Chroma vector store</p><p><i /> Fine-tuned flan-t5-small generation</p></div>
      </aside>

      <section className="rag-chat">
        <div className="demo-panel-title"><span>Grounded session</span><i>Evidence required</i></div>
        <div className="rag-chat-thread">
          <div className="rag-intro"><div>✦</div><h2>Ask the reference library</h2><p>Type any question. The demo retrieves relevant passages, declines unsupported questions, and links every answer to its evidence.</p></div>
          <div className="rag-suggestions">{questions.map((item) => <button type="button" key={item.question} onClick={() => answerQuestion(item.question)}>{item.question}</button>)}</div>
          {turns.slice(-5).map((turn) => <div className="rag-turn" key={turn.id}><div className="rag-message rag-user"><span>You</span><p>{turn.question}</p></div><div className="rag-message rag-assistant"><span>Chart & Query</span>{turn.pending ? <div className="rag-thinking" aria-label="Finding grounded answer"><i /><i /><i /></div> : <p>{turn.answer}</p>}</div></div>)}
          <div ref={threadEndRef} />
        </div>
        <form className="rag-composer" onSubmit={submit}><input aria-label="Ask a healthcare reference question" value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask about the indexed references…" disabled={thinking} /><button type="submit" disabled={thinking || !input.trim()}>{thinking ? "Reading" : "Send"} <Arrow /></button></form>
      </section>

      <aside className="rag-evidence">
        <div className="demo-panel-title"><span>Evidence</span><i>{selected.sources.length} source{selected.sources.length > 1 ? "s" : ""}</i></div>
        <div className={`evidence-score ${selected.grounding || "supported"}`}><span>Grounding status</span><strong><i />{selected.grounding === "unsupported" ? "Insufficient evidence" : selected.grounding === "partial" ? "Related evidence only" : "Supported"}</strong></div>
        {selected.sources.map((source, index) => <article key={`${source.title}-${index}`}><div><span>[{index + 1}] {source.section}</span><b>{Math.round(source.score * 100)}% match</b></div><h3>{source.title}</h3><p>{source.excerpt}</p><button type="button">Open excerpt <Arrow diagonal /></button></article>)}
        <p className="demo-disclaimer">{project.detail.disclaimer}</p>
      </aside>
    </div>
  );
}

function parseReceiptText(text) {
  const normalized = text.replace(/\s+/g, " ");
  const age = normalized.match(/(?:driver\s*)?age\s*[:#-]?\s*(\d{2})/i)?.[1];
  const deductible = normalized.match(/deductible\s*[:#-]?\s*\$?([\d,]+)/i)?.[1]?.replaceAll(",", "");
  const policy = /all\s*perils/i.test(normalized) ? "All Perils" : /collision/i.test(normalized) ? "Collision" : /liability/i.test(normalized) ? "Liability" : null;
  const fault = /third\s*party/i.test(normalized) ? "Third Party" : /policy\s*holder|at[-\s]?fault/i.test(normalized) ? "Policy Holder" : null;
  return { age: age ? Number(age) : null, deductible: deductible ? Number(deductible) : null, policy, fault };
}

const MODEL_LABELS = {
  logistic_regression: "Logistic Regression",
  svm: "SVM",
  naive_bayes: "Naive Bayes",
  feature_attention_nn: "Feature-Attention NN",
};
const FAULT_OPTIONS = ["Policy Holder", "Third Party"];
const BASE_POLICY_OPTIONS = ["All Perils", "Collision", "Liability"];
const VEHICLE_CATEGORY_OPTIONS = ["Sedan", "Sport", "Utility"];
const AGE_OF_POLICY_HOLDER_OPTIONS = ["16 to 17", "18 to 20", "21 to 25", "26 to 30", "31 to 35", "36 to 40", "41 to 50", "51 to 65", "over 65"];
const AGE_OF_VEHICLE_OPTIONS = ["new", "2 years", "3 years", "4 years", "5 years", "6 years", "7 years", "more than 7"];
const PAST_CLAIMS_OPTIONS = ["none", "1", "2 to 4", "more than 4"];
const DEFAULT_SCENARIO = {
  Fault: "Third Party", BasePolicy: "Liability", Deductible: 400, Age: 35,
  AgeOfPolicyHolder: "31 to 35", AgeOfVehicle: "3 years", VehicleCategory: "Sedan", PastNumberOfClaims: "none",
};

function FraudDemo({ project }) {
  const [tab, setTab] = useState("overview");
  const [modelKey, setModelKey] = useState("logistic_regression");
  const [scenario, setScenario] = useState(DEFAULT_SCENARIO);
  const [receipt, setReceipt] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [features, setFeatures] = useState(null);
  const [claims, setClaims] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [scoring, setScoring] = useState(true);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch(`${API_BASE}/api/v1/fraud/model-comparison`).then((r) => r.ok ? r.json() : Promise.reject(new Error("Model comparison unavailable"))),
      fetch(`${API_BASE}/api/v1/fraud/feature-importance`).then((r) => r.ok ? r.json() : Promise.reject(new Error("Feature importance unavailable"))),
      fetch(`${API_BASE}/api/v1/fraud/claims?limit=25`).then((r) => r.ok ? r.json() : Promise.reject(new Error("Claims queue unavailable"))),
    ]).then(([comparisonData, featureData, claimsData]) => {
      if (!active) return;
      setComparison(comparisonData);
      setFeatures(featureData);
      setClaims(claimsData);
    }).catch((error) => { if (active) setLoadError(error.message); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      fetch(`${API_BASE}/api/v1/fraud/predict`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ claim: scenario }),
      }).then((r) => r.ok ? r.json() : Promise.reject(new Error("Scoring unavailable")))
        .then((data) => { if (active) setPrediction(data); })
        .catch(() => { if (active) setPrediction(null); })
        .finally(() => { if (active) setScoring(false); });
    }, 300);
    return () => { active = false; window.clearTimeout(timer); };
  }, [scenario]);

  function updateScenario(patch) {
    setScenario((current) => ({ ...current, ...patch }));
    setScoring(true);
  }

  async function ingestReceipt(file) {
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      setReceipt({ error: "Please choose a file smaller than 8 MB." });
      return;
    }
    const isText = file.type.startsWith("text/") || /\.(txt|csv|json)$/i.test(file.name);
    const text = isText ? await file.text() : "";
    const extracted = isText ? parseReceiptText(text) : {};
    updateScenario({
      ...(extracted.age ? { Age: extracted.age } : {}),
      ...(extracted.deductible ? { Deductible: extracted.deductible } : {}),
      ...(extracted.policy ? { BasePolicy: extracted.policy } : {}),
      ...(extracted.fault ? { Fault: extracted.fault } : {}),
    });
    setReceipt({
      name: file.name,
      type: file.type || "unknown",
      size: file.size,
      isImage: file.type.startsWith("image/"),
      preview: file.type.startsWith("image/") ? URL.createObjectURL(file) : null,
      extractedCount: Object.values(extracted).filter((value) => value !== null && value !== undefined).length,
      text: text.slice(0, 700),
    });
    setTab("receipt");
  }

  function onReceiptChange(event) {
    ingestReceipt(event.target.files?.[0]);
    event.target.value = "";
  }

  const modelLabel = MODEL_LABELS[modelKey];
  const threshold = comparison?.thresholds?.[modelKey] ?? 0.5;
  const probability = prediction?.probabilities?.[modelKey] ?? null;
  const flagged = probability !== null && probability >= threshold;

  return (
    <div className="fraud-dashboard demo-page-pad">
      <div className="fraud-heading"><div><p>MODEL REVIEW CONSOLE</p><h1>Claims Audit</h1></div><div className="fraud-replication"><i>✓</i><span>Paper replication</span><strong>2 of 2 headline findings reproduced</strong></div></div>
      <div className="demo-tabs">{[["overview", "Model overview"], ["queue", "Claims queue"], ["receipt", "Receipt intake"], ["score", "Score a claim"]].map(([key, label]) => <button type="button" key={key} onClick={() => setTab(key)} className={tab === key ? "active" : ""}>{label}</button>)}</div>
      {loadError && <p className="receipt-error">{loadError}</p>}

      {tab === "overview" && comparison && features && <>
        <div className="fraud-stats">
          <DemoCard label="Dataset" value="15,420" note="real historical claims" />
          <DemoCard label="Best accuracy" value={`${(comparison.models[comparison.this_run.best_accuracy_model].accuracy * 100).toFixed(1)}%`} note={`${MODEL_LABELS[comparison.this_run.best_accuracy_model]} · reproduced paper`} accent />
          <DemoCard label="Best F1" value={comparison.models[comparison.this_run.best_f1_model].f1.toFixed(3)} note={MODEL_LABELS[comparison.this_run.best_f1_model]} />
          <DemoCard label="Validated models" value="04" note="three classical + neural" />
        </div>
        <section className="demo-card fraud-model-card"><div className="demo-section-title"><div><span>Model comparison</span><h2>Threshold-aware test results</h2></div><p>Each threshold was selected on validation data to maximize F1—not assumed to be 0.5.</p></div>
          <div className="fraud-model-table"><div className="fraud-table-head"><span>Model</span><span>Accuracy</span><span>Precision</span><span>Recall</span><span>F1</span><span>MCC</span></div>
            {Object.entries(comparison.models).map(([key, item]) => <div key={key}><strong>{MODEL_LABELS[key]}{key === comparison.this_run.best_accuracy_model && <em>Accuracy winner</em>}{key === comparison.this_run.best_f1_model && <em>F1 winner</em>}</strong><span>{item.accuracy.toFixed(3)}</span><span>{item.precision.toFixed(3)}</span><span>{item.recall.toFixed(3)}</span><b>{item.f1.toFixed(3)}</b><span>{item.mcc.toFixed(3)}</span></div>)}
          </div>
        </section>
        <section className="demo-card fraud-feature-card"><div className="demo-section-title"><div><span>Feature selection</span><h2>Boruta confirmed signal</h2></div><p>Shadow-feature permutation testing over 60 iterations.</p></div><div className="feature-bars">{features.results.filter((f) => f.confirmed).slice(0, 8).map((feature) => <div key={feature.feature}><span>{feature.feature}</span><i><b style={{ width: `${feature.hit_rate * 100}%` }} /></i><strong>{Math.round(feature.hit_rate * 100)}%</strong></div>)}</div></section>
      </>}

      {tab === "queue" && claims && <section className="demo-card fraud-queue-card"><div className="demo-section-title"><div><span>Held-out cases</span><h2>Investigation queue</h2></div><label>Risk model<select value={modelKey} onChange={(event) => setModelKey(event.target.value)}>{Object.keys(MODEL_LABELS).map((key) => <option key={key} value={key}>{MODEL_LABELS[key]}</option>)}</select></label></div>
        <div className="claim-table"><div className="claim-head"><span>Claim</span><span>Vehicle / policy</span><span>Fault</span><span>Model risk</span><span>Threshold</span><span>Status</span><span>Actual</span></div>
          {[...claims.claims].sort((a, b) => b.predicted_probability[modelKey] - a.predicted_probability[modelKey]).map((claim) => {
            const risk = claim.predicted_probability[modelKey];
            const claimFlagged = risk >= threshold;
            return <div key={claim.claim_id}><strong>{claim.claim_id}</strong><span>{claim.Make}<small>{claim.PolicyType}</small></span><span>{claim.Fault}</span><b>{Math.round(risk * 100)}%</b><span>{Math.round(threshold * 100)}%</span><em className={claimFlagged ? "flagged" : "clear"}>{claimFlagged ? "Review" : "Clear"}</em><span className={claim.actual_fraud ? "actual-fraud" : ""}>{claim.actual_fraud ? "Fraud" : "Legitimate"}</span></div>;
          })}
        </div>
      </section>}

      {tab === "receipt" && <section className="receipt-grid"><div className="demo-card receipt-intake"><div className="demo-section-title"><div><span>Document intake</span><h2>Upload a claims receipt</h2></div><p>Text/CSV receipts are extracted automatically. Images and PDFs are accepted for preview and field confirmation.</p></div><label className="receipt-drop" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); ingestReceipt(event.dataTransfer.files?.[0]); }}><input type="file" accept="image/*,.pdf,.txt,.csv,.json,application/pdf,text/plain,text/csv,application/json" onChange={onReceiptChange} /><b>↑</b><strong>{receipt?.name || "Drop a receipt here or browse"}</strong><span>PNG, JPG, PDF, TXT, CSV or JSON · max 8 MB</span></label>{receipt?.error && <p className="receipt-error">{receipt.error}</p>}{receipt?.name && <div className="receipt-file"><div className="receipt-preview">{receipt.preview ? <Image src={receipt.preview} alt="Uploaded receipt preview" width={96} height={96} unoptimized /> : <span>{receipt.type.includes("pdf") ? "PDF" : "DOC"}</span>}</div><div><strong>{receipt.name}</strong><p>{(receipt.size / 1024).toFixed(1)} KB · processed in this browser</p><small>{receipt.extractedCount ? `${receipt.extractedCount} structured fields extracted` : "File received — confirm the claim fields before scoring"}</small></div></div>}</div><div className="demo-card receipt-fields"><div className="demo-section-title"><div><span>Human confirmation</span><h2>Extracted claim fields</h2></div></div><div className="receipt-field-grid"><label>Driver age<input type="number" value={scenario.Age} onChange={(event) => updateScenario({ Age: Number(event.target.value) })} /></label><label>Fault<select value={scenario.Fault} onChange={(event) => updateScenario({ Fault: event.target.value })}>{FAULT_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Base policy<select value={scenario.BasePolicy} onChange={(event) => updateScenario({ BasePolicy: event.target.value })}>{BASE_POLICY_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Deductible<input type="number" step="100" value={scenario.Deductible} onChange={(event) => updateScenario({ Deductible: Number(event.target.value) })} /></label></div><div className="receipt-risk"><span>Model risk ({modelLabel})</span><strong>{probability === null ? "…" : `${Math.round(probability * 100)}%`}</strong><em className={flagged ? "flagged" : "clear"}>{scoring ? "Scoring…" : flagged ? "Route to review" : "Below threshold"}</em></div><button type="button" className="receipt-score-button" onClick={() => setTab("score")}>Open full scoring view →</button><p className="receipt-privacy">Demo files are processed locally; only the fields below are sent to the model for scoring. Do not upload real personal or protected information.</p></div></section>}

      {tab === "score" && <section className="fraud-score-grid"><form className="demo-card score-form" onSubmit={(event) => event.preventDefault()}><div className="demo-section-title"><div><span>Scenario builder</span><h2>{receipt?.name ? "Review uploaded claim" : "Score a claim"}</h2></div><p>Sent live to the trained models — every other field a model needs defaults to a typical claim.</p></div><label>Driver age<input type="number" value={scenario.Age} onChange={(event) => updateScenario({ Age: Number(event.target.value) })} /></label><label>Age of policyholder<select value={scenario.AgeOfPolicyHolder} onChange={(event) => updateScenario({ AgeOfPolicyHolder: event.target.value })}>{AGE_OF_POLICY_HOLDER_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Fault<select value={scenario.Fault} onChange={(event) => updateScenario({ Fault: event.target.value })}>{FAULT_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Base policy<select value={scenario.BasePolicy} onChange={(event) => updateScenario({ BasePolicy: event.target.value })}>{BASE_POLICY_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Vehicle category<select value={scenario.VehicleCategory} onChange={(event) => updateScenario({ VehicleCategory: event.target.value })}>{VEHICLE_CATEGORY_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Age of vehicle<select value={scenario.AgeOfVehicle} onChange={(event) => updateScenario({ AgeOfVehicle: event.target.value })}>{AGE_OF_VEHICLE_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Past claims<select value={scenario.PastNumberOfClaims} onChange={(event) => updateScenario({ PastNumberOfClaims: event.target.value })}>{PAST_CLAIMS_OPTIONS.map((o) => <option key={o}>{o}</option>)}</select></label><label>Deductible<input type="number" step="100" value={scenario.Deductible} onChange={(event) => updateScenario({ Deductible: Number(event.target.value) })} /></label><label className="inline-upload">Receipt<input type="file" accept="image/*,.pdf,.txt,.csv,.json" onChange={onReceiptChange} /><span>{receipt?.name || "Upload receipt"}</span></label></form><div className="demo-card score-result"><label className="score-model-select">Risk model<select value={modelKey} onChange={(event) => setModelKey(event.target.value)}>{Object.keys(MODEL_LABELS).map((key) => <option key={key} value={key}>{MODEL_LABELS[key]}</option>)}</select></label><span>Live model risk</span><div className="risk-ring" style={{ "--risk": `${(probability ?? 0) * 100}%` }}><strong>{probability === null ? "…" : `${Math.round(probability * 100)}%`}</strong><small>{scoring ? "scoring…" : "review score"}</small></div><h3>{flagged ? "Route to investigator" : "Below review threshold"}</h3><p>Threshold {Math.round(threshold * 100)}% (F1-optimal, tuned on a held-out validation split). This is an educational demo, not a claim decision or fraud determination.</p></div></section>}
      <p className="demo-disclaimer demo-page-disclaimer">{project.detail.disclaimer}</p>
    </div>
  );
}

function signedPercent(value, digits = 2) {
  if (!Number.isFinite(value)) return "—";
  return `${value >= 0 ? "+" : ""}${(value * 100).toFixed(digits)}%`;
}

function money(value, digits = 2) {
  return Number.isFinite(value) ? `$${value.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits })}` : "—";
}

function LiveFeedState({ loading, error, onRetry }) {
  if (loading) return <div className="live-feed-state"><i /><div><strong>Refreshing real-world data</strong><span>Downloading history and running a chronological train/test split…</span></div></div>;
  if (error) return <div className="live-feed-state error"><b>!</b><div><strong>Live feed unavailable</strong><span>{error}</span></div><button type="button" onClick={onRetry}>Retry</button></div>;
  return null;
}

function GoldDemo({ project }) {
  const [horizon, setHorizon] = useState("weekly");
  const [live, setLive] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  function refresh() {
    setLoading(true);
    setError("");
    fetch(`${API_BASE}/api/v1/market/gold`)
      .then((response) => response.ok ? response.json() : response.json().then((body) => Promise.reject(new Error(body.detail || body.error))))
      .then((data) => setLive(data))
      .catch((reason) => setError(reason.message || "The provider did not return data."))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    let active = true;
    const load = () => {
      setLoading(true);
      fetch(`${API_BASE}/api/v1/market/gold`)
        .then((response) => response.ok ? response.json() : response.json().then((body) => Promise.reject(new Error(body.detail || body.error))))
        .then((data) => { if (active) setLive(data); })
        .catch((reason) => { if (active) setError(reason.message || "The provider did not return data."); })
        .finally(() => { if (active) setLoading(false); });
    };
    const kickoff = window.setTimeout(load, 0);
    const timer = window.setInterval(load, 5 * 60 * 1000);
    return () => { active = false; window.clearTimeout(kickoff); window.clearInterval(timer); };
  }, []);

  const view = live?.[horizon];
  const metric = view?.metrics;
  return (
    <div className="gold-dashboard demo-page-pad">
      <div className="market-heading"><div><p>BULLION DESK / XAU-USD</p><h1>Live multi-horizon monitor</h1></div><button type="button" className="market-status refresh-market" onClick={refresh}><i /> Live feeds connected<span>{live ? `${live.proxy.quote.market_status} · ${live.proxy.quote.source} · refresh ↻` : "Connecting to market feeds…"}</span></button></div>
      <div className="horizon-toggle"><button type="button" onClick={() => setHorizon("daily")} className={horizon === "daily" ? "active" : ""}>Next day</button><button type="button" onClick={() => setHorizon("weekly")} className={horizon === "weekly" ? "active" : ""}>Next week</button></div>
      <LiveFeedState loading={loading} error={error} onRetry={refresh} />
      {live && view && <>{live.data_warnings?.length > 0 && <div className="market-data-note">Feed fallback active: {live.data_warnings.join(" ")}</div>}<div className="gold-stats"><DemoCard label={live.spot.is_proxy ? "Gold futures proxy" : "Latest XAU spot"} value={money(live.spot.price)} note={`${live.spot.source} · ${new Date(live.spot.updated_at).toLocaleString()}`} /><DemoCard label={live.proxy.quote.is_real_time ? "Real-time GLD" : "Latest GLD trade"} value={money(live.proxy.quote.price)} note={`${live.proxy.quote.market_status} · ${live.proxy.quote.as_of}`} /><DemoCard label={`${horizon} GLD forecast`} value={money(view.predicted_proxy_price)} note={signedPercent(view.predicted_return)} accent /><DemoCard label="Held-out direction" value={`${(metric.direction * 100).toFixed(1)}%`} note={`${live.test_samples} test observations`} /></div>
      <div className="gold-main-grid"><section className="demo-card gold-chart-card"><div className="demo-section-title"><div><span>Actual vs predicted</span><h2>{horizon === "daily" ? "One-day" : "Five-day"} GLD proxy backtest</h2></div><p>Every predicted point uses only information available before its actual observation.</p></div><LineChart series={view.series} keys={["actual", "predicted", "baseline"]} labels={["Actual close", "Predicted close", "Last-close baseline"]} /><div className="chart-metrics"><span>Return RMSE <strong>{metric.rmse.toFixed(5)}</strong></span><span>Baseline <strong>{metric.baseline_rmse.toFixed(5)}</strong></span><span>Train / test <strong>{live.train_samples} / {live.test_samples}</strong></span></div></section>
      <section className="demo-card factor-card"><div className="demo-section-title"><div><span>Latest macro readings</span><h2>Market context</h2></div></div>{live.macros.map((factor) => <div className="live-factor-row" key={factor.id}><div><strong>{factor.name}</strong><span>{factor.provider} · as of {factor.date}</span></div><b>{factor.value.toFixed(2)}{factor.unit}</b><em className={factor.direction}>{factor.change >= 0 ? "↑" : "↓"} {Math.abs(factor.change).toFixed(2)}</em></div>)}<p>Macro changes are included in the live benchmark features. They are context, not proof of causality.</p></section></div>
      <AttentionStrip weights={live.attention} />
      <section className="demo-card model-run-card"><div><span>LIVE MODEL RUN</span><h3>Macro-augmented attention-pooling Transformer</h3><p>Real GLD OHLCV is aligned with U.S. Treasury yields, Cboe VIX, the U.S. Dollar Index, and WTI futures. Each provider fails independently, so a macro outage cannot disable the price model.</p></div><div><span>DATA FRESHNESS</span><strong>{live.as_of}</strong><small>Quotes refresh every five minutes; daily macro publication schedules still apply.</small></div><div><span>IMPORTANT DISTINCTION</span><strong>XAU spot ≠ GLD share price</strong><small>The current bullion quote is shown separately from the investable proxy used for the live backtest.</small></div></section><div className="data-source-links"><span>Live sources</span><a href="https://www.nasdaq.com/market-activity/etf/gld/historical" target="_blank" rel="noreferrer">Nasdaq GLD ↗</a><a href="https://home.treasury.gov/resource-center/data-chart-center/interest-rates" target="_blank" rel="noreferrer">U.S. Treasury ↗</a><a href="https://www.cboe.com/tradable_products/vix/vix_historical_data/" target="_blank" rel="noreferrer">Cboe VIX ↗</a><a href="https://gold-api.com/docs" target="_blank" rel="noreferrer">XAU spot ↗</a></div></>}
      <p className="demo-disclaimer demo-page-disclaimer">{project.detail.disclaimer} Current values can be delayed or revised by their source providers.</p>
    </div>
  );
}

function VolatilityDemo({ project }) {
  const [tickerCode, setTickerCode] = useState(project.demo.tickers[0].ticker);
  const ticker = project.demo.tickers.find((item) => item.ticker === tickerCode);
  const [mode, setMode] = useState("price");
  const [cache, setCache] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const live = cache[tickerCode];

  function refresh(symbol = tickerCode) {
    setLoading(true);
    setError("");
    fetch(`${API_BASE}/api/v1/market/stock/${encodeURIComponent(symbol)}`)
      .then((response) => response.ok ? response.json() : response.json().then((body) => Promise.reject(new Error(body.detail || body.error))))
      .then((data) => setCache((current) => ({ ...current, [symbol]: data })))
      .catch((reason) => setError(reason.message || "The provider did not return data."))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    let active = true;
    const symbol = tickerCode;
    const load = () => {
      setLoading(true);
      setError("");
      fetch(`${API_BASE}/api/v1/market/stock/${encodeURIComponent(symbol)}`)
        .then((response) => response.ok ? response.json() : response.json().then((body) => Promise.reject(new Error(body.detail || body.error))))
        .then((data) => { if (active) setCache((current) => ({ ...current, [symbol]: data })); })
        .catch((reason) => { if (active) setError(reason.message || "The provider did not return data."); })
        .finally(() => { if (active) setLoading(false); });
    };
    const kickoff = window.setTimeout(load, 0);
    const timer = window.setInterval(load, 5 * 60 * 1000);
    return () => { active = false; window.clearTimeout(kickoff); window.clearInterval(timer); };
  }, [tickerCode]);

  const metrics = mode === "price" ? live?.price_metrics : live?.volatility_metrics;
  const series = mode === "price" ? live?.price_series : live?.volatility_series;
  const beatsBaseline = metrics ? metrics.rmse < metrics.baseline_rmse : false;

  return (
    <div className="vol-dashboard">
      <aside className="vol-sidebar"><div className="vol-sidebar-head"><span>Real equity universe</span><b>05 Nasdaq-listed names</b></div>{project.demo.tickers.map((item) => <button type="button" key={item.ticker} onClick={() => setTickerCode(item.ticker)} className={tickerCode === item.ticker ? "active" : ""}><span>{item.ticker}</span><div><strong>{item.name}</strong><small>{item.sector}</small></div><i /></button>)}<div className="vol-model-card"><span>Live benchmark</span><strong>Attention-pooling Transformer</strong><p>Real OHLCV · 80/20 time split · no shuffle</p></div></aside>
      <section className="vol-main"><div className="vol-heading"><div><p>{ticker.ticker} / {ticker.sector}</p><h1>{ticker.name}</h1></div>{live && <button type="button" onClick={() => refresh()} className={beatsBaseline ? "baseline-win" : "baseline-loss"}><span>{beatsBaseline ? "Model leads" : "Baseline leads"} · refresh ↻</span><strong>RMSE {metrics.rmse.toFixed(4)} vs {metrics.baseline_rmse.toFixed(4)}</strong></button>}</div>
        <div className="horizon-toggle vol-mode-toggle"><button type="button" onClick={() => setMode("price")} className={mode === "price" ? "active" : ""}>Price · actual vs predicted</button><button type="button" onClick={() => setMode("volatility")} className={mode === "volatility" ? "active" : ""}>5-day volatility</button></div>
        <LiveFeedState loading={loading} error={error} onRetry={() => refresh()} />
        {live && <>{live.data_warnings?.length > 0 && <div className="market-data-note">Feed fallback active: {live.data_warnings.join(" ")}</div>}<div className="vol-stats"><DemoCard label={live.quote.is_real_time ? "Real-time last sale" : "Latest available trade"} value={money(live.quote.price)} note={`${live.quote.market_status} · ${live.quote.source} · ${live.quote.as_of}`} /><DemoCard label="Next-close forecast" value={money(live.predicted_close)} note={signedPercent(live.predicted_return)} accent /><DemoCard label="5-day volatility" value={`${(live.predicted_volatility * 100).toFixed(1)}%`} note="annualized forecast" /><DemoCard label="Held-out observations" value={String(live.test_samples)} note={`${live.train_samples} training samples`} /></div>
        <section className="demo-card vol-chart-card"><div className="demo-section-title"><div><span>Real-data walk-forward view</span><h2>{mode === "price" ? "Actual close vs one-step forecast" : "Predicted vs realized volatility"}</h2></div><p>Predictions are produced chronologically; future observations never enter the training features.</p></div><LineChart series={series} keys={["actual", "predicted", "baseline"]} labels={mode === "price" ? ["Actual close", "Predicted close", "Last close"] : ["Realized vol", "Predicted vol", "Persistence"]} /><div className="chart-metrics"><span>Model RMSE <strong>{metrics.rmse.toFixed(5)}</strong></span><span>Baseline <strong>{metrics.baseline_rmse.toFixed(5)}</strong></span>{mode === "price" && <span>Direction <strong>{(metrics.direction * 100).toFixed(1)}%</strong></span>}{mode === "volatility" && <span>QLIKE <strong>{metrics.qlike.toFixed(4)}</strong></span>}</div></section>
        <AttentionStrip weights={live.attention} />
        <section className="stock-context-grid"><div className="demo-card macro-tape"><div className="demo-section-title"><div><span>Macro monitor</span><h2>Latest market conditions</h2></div></div>{live.macros.map((macro) => <div className="macro-tape-row" key={macro.id}><div><strong>{macro.name}</strong><span>{macro.provider} · {macro.influence} · {macro.date}</span></div><b>{macro.value.toFixed(2)}{macro.unit}</b><em className={macro.direction}>{macro.change >= 0 ? "↑" : "↓"} {Math.abs(macro.change).toFixed(2)}</em></div>)}</div><div className="demo-card model-run-card compact"><div><span>TRAIN / TEST</span><strong>{live.train_samples} / {live.test_samples}</strong><small>Chronological 80/20 split from 2019 to {live.as_of}</small></div><div><span>SOURCE</span><strong>{live.source}</strong><small>{live.observations.toLocaleString()} real daily observations</small></div><div><span>REFRESHED</span><strong>{new Date(live.refreshed_at).toLocaleTimeString()}</strong><small>Automatically refreshes every five minutes</small></div></div></section><div className="data-source-links"><span>Live sources</span><a href={`https://www.nasdaq.com/market-activity/stocks/${tickerCode.toLowerCase()}/historical`} target="_blank" rel="noreferrer">Nasdaq {tickerCode} ↗</a><a href="https://home.treasury.gov/resource-center/data-chart-center/interest-rates" target="_blank" rel="noreferrer">U.S. Treasury ↗</a><a href="https://www.cboe.com/tradable_products/vix/vix_historical_data/" target="_blank" rel="noreferrer">Cboe VIX ↗</a></div></>}
        <p className="demo-disclaimer demo-page-disclaimer">{project.detail.disclaimer}</p>
      </section>
    </div>
  );
}

export default function ProjectDemo({ slug }) {
  const [projects, setProjects] = useState(fallbackPortfolio.projects);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/v1/portfolio`, { signal: controller.signal })
      .then((response) => response.ok ? response.json() : Promise.reject(new Error("Portfolio API unavailable")))
      .then((data) => setProjects(data.projects))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  const project = projects.find((item) => item.slug === slug) || fallbackPortfolio.projects.find((item) => item.slug === slug);
  if (!project) return <main className="project-missing"><p>Demo not found.</p><Link href="/#work">Return to selected work</Link></main>;

  const dashboards = { rag: RagDemo, fraud: FraudDemo, gold: GoldDemo, volatility: VolatilityDemo };
  const Dashboard = dashboards[project.demo.type];

  return <main className={`project-demo demo-${project.demo.type}`}><DemoTopbar project={project} /><Dashboard project={project} /></main>;
}
