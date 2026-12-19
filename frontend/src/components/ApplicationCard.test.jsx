import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import ApplicationCard from "./ApplicationCard";

const app = { id: 3, company: "Acme", role: "Dev", status: "interviewing", date_applied: "2026-12-01", analysis: null };

const renderCard = (props) =>
  render(
    <MemoryRouter>
      <Routes>
        <Route path="/" element={<ApplicationCard application={app} {...props} />} />
        <Route path="/tailor/:id" element={<p>tailor page</p>} />
      </Routes>
    </MemoryRouter>
  );

describe("ApplicationCard", () => {
  it("on the board: role links to the application, no repeated status badge", () => {
    renderCard({ actions: { onMove: vi.fn(), onEdit: vi.fn(), onDelete: vi.fn() } });
    expect(screen.getByRole("link", { name: "Dev" })).toHaveAttribute("href", "/applications/3/edit");
    expect(screen.queryByText("Interviewing")).not.toBeInTheDocument();
  });

  it("as a preview: shows the status badge and no menu", () => {
    renderCard({});
    expect(screen.getByText("Interviewing")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /actions for/i })).not.toBeInTheDocument();
  });

  it("menu offers moves, Edit, Tailor CV and Delete", async () => {
    const actions = { onMove: vi.fn(), onEdit: vi.fn(), onDelete: vi.fn() };
    renderCard({ actions });
    await userEvent.click(screen.getByRole("button", { name: "Actions for Acme, Dev" }));
    const items = screen.getAllByRole("menuitem").map((el) => el.textContent);
    expect(items).toEqual(["Move to Applied", "Move to Offer", "Move to Rejected", "Edit", "Tailor CV", "Delete"]);
    await userEvent.click(screen.getByRole("menuitem", { name: "Move to Offer" }));
    expect(actions.onMove).toHaveBeenCalledWith(app, "offer");
    await userEvent.click(screen.getByRole("button", { name: "Actions for Acme, Dev" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Tailor CV" }));
    expect(screen.getByText("tailor page")).toBeInTheDocument();
  });

  it("shows the stored fit score", () => {
    render(
      <MemoryRouter>
        <ApplicationCard application={{ ...app, analysis: { fit_score: 64, fit_reasoning: "ok" } }} />
      </MemoryRouter>
    );
    expect(screen.getByText("Fit 64")).toBeInTheDocument();
  });
});
