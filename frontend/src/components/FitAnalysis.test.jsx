import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import FitAnalysis from "./FitAnalysis";
import { api } from "../api/client";

vi.mock("../api/client");

const JD = "Python backend engineer with FastAPI and SQL.";
const analysis = {
  fit_score: 77, fit_reasoning: "Good overlap.", emphasize: ["FastAPI project"],
  requirements: ["Python"], nice_to_haves: [],
};
const base = { id: 5, job_description: JD, analysis: null, analyzed_at: null };

const setup = (application, jobDescription = application.job_description ?? "") => {
  const onUpdated = vi.fn();
  render(<FitAnalysis application={application} jobDescription={jobDescription} onUpdated={onUpdated} />);
  return onUpdated;
};

describe("FitAnalysis", () => {
  it("runs the analysis and hands the updated application to the parent", async () => {
    const updated = { ...base, analysis, analyzed_at: "2026-12-19T10:00:00" };
    api.mockResolvedValue(updated);
    const onUpdated = setup(base);
    await userEvent.click(screen.getByRole("button", { name: "Analyze fit" }));
    expect(api).toHaveBeenCalledWith("/applications/5/analysis", { method: "POST" });
    expect(onUpdated).toHaveBeenCalledWith(updated);
  });

  it("shows a stored result without calling the API, and offers Re-analyze", () => {
    setup({ ...base, analysis, analyzed_at: "2026-12-19T10:00:00" });
    expect(screen.getByText("77")).toBeInTheDocument();
    expect(screen.getByText("Good overlap.")).toBeInTheDocument();
    expect(screen.getByText("FastAPI project")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Re-analyze" })).toBeEnabled();
    expect(api).not.toHaveBeenCalled();
  });

  it("is disabled until a long-enough description is saved", () => {
    setup({ ...base, job_description: "short" });
    expect(screen.getByRole("button", { name: "Analyze fit" })).toBeDisabled();
    expect(screen.getByText(/at least 20 characters/)).toBeInTheDocument();
  });

  it("is disabled while the form has unsaved description edits", () => {
    setup(base, JD + " Also Rust.");
    expect(screen.getByRole("button", { name: "Analyze fit" })).toBeDisabled();
    expect(screen.getByText(/Save your changes first/)).toBeInTheDocument();
  });

  it("shows the server's error message", async () => {
    api.mockRejectedValue(new Error("Save your CV on the My CV page first."));
    setup(base);
    await userEvent.click(screen.getByRole("button", { name: "Analyze fit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Save your CV");
  });
});
