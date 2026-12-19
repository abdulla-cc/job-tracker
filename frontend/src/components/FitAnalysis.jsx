/**
 * FitAnalysis: the AI fit check for one saved application (edit page).
 *
 * The result is stored on the application, so it shows instantly on later
 * visits and only a click on the button spends an AI call. Editing the job
 * description on the server clears the stored result, because it described
 * the old text.
 */

import { useState } from "react";
import { api } from "../api/client";

const MIN_JD_LENGTH = 20;

function formatWhen(iso) {
  // The server sends UTC without a zone suffix; add one so it shows in local time
  const date = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
  return date.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export default function FitAnalysis({ application, jobDescription, onUpdated }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const savedJd = (application.job_description || "").trim();
  const unsavedEdit = jobDescription.trim() !== savedJd;
  const tooShort = savedJd.length < MIN_JD_LENGTH;
  const { analysis, analyzed_at } = application;

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      onUpdated(await api(`/applications/${application.id}/analysis`, { method: "POST" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  let hint = null;
  if (tooShort) hint = "Save a job description (at least 20 characters) to analyze your fit.";
  else if (unsavedEdit) hint = "Save your changes first. The analysis uses the saved description.";

  return (
    <section className="fit-analysis" aria-labelledby="fit-analysis-title">
      <h2 id="fit-analysis-title" className="fit-analysis-title">AI fit analysis</h2>

      {analysis && (
        <div className="fit-analysis-result">
          <p className="fit-analysis-score">
            <strong>{analysis.fit_score}</strong>
            <span>/100 fit</span>
          </p>
          <p>{analysis.fit_reasoning}</p>
          {analysis.emphasize.length > 0 && (
            <>
              <h3>Emphasize in your application</h3>
              <ul>{analysis.emphasize.map((item) => <li key={item}>{item}</li>)}</ul>
            </>
          )}
          {analysis.requirements.length > 0 && (
            <>
              <h3>Requirements</h3>
              <ul>{analysis.requirements.map((item) => <li key={item}>{item}</li>)}</ul>
            </>
          )}
          {analyzed_at && <p className="fit-analysis-when">Analyzed {formatWhen(analyzed_at)}</p>}
        </div>
      )}

      {hint && <p className="fit-analysis-hint">{hint}</p>}
      {error && <p role="alert" className="fit-analysis-error">{error}</p>}

      <button
        type="button"
        className="btn btn-outline"
        onClick={run}
        disabled={busy || tooShort || unsavedEdit}
      >
        {busy ? "Analyzing…" : analysis ? "Re-analyze" : "Analyze fit"}
      </button>
    </section>
  );
}
