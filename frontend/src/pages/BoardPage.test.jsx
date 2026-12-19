import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import BoardPage from "./BoardPage";
import { api, apiList } from "../api/client";

vi.mock("../api/client");

const apps = [
  { id: 1, company: "Acme", role: "Dev", status: "applied", date_applied: "2026-12-01", analysis: null },
  { id: 2, company: "Globex", role: "SRE", status: "offer", date_applied: "2026-12-02", analysis: null },
];

const renderBoard = async () => {
  apiList.mockResolvedValue({ items: apps, total: 2 });
  api.mockResolvedValue(null);
  const view = render(<MemoryRouter><BoardPage /></MemoryRouter>);
  await screen.findByText("Acme");
  return view;
};

const deleteAcme = async (user) => {
  await user.click(screen.getByRole("button", { name: "Actions for Acme, Dev" }));
  await user.click(screen.getByRole("menuitem", { name: "Delete" }));
};

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));

describe("BoardPage delete with undo", () => {
  it("removes the card at once and offers Undo; Undo restores it without calling the server", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await renderBoard();
    await deleteAcme(user);
    expect(screen.queryByText("Acme")).not.toBeInTheDocument();
    expect(screen.getByText("Deleted Acme – Dev")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.getByText("Acme")).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    expect(api).not.toHaveBeenCalledWith("/applications/1", expect.objectContaining({ method: "DELETE" }));
  });

  it("deletes on the server once the undo window passes", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await renderBoard();
    await deleteAcme(user);
    expect(api).not.toHaveBeenCalled();
    await act(() => vi.advanceTimersByTimeAsync(6_500));
    expect(api).toHaveBeenCalledWith("/applications/1", { method: "DELETE", keepalive: true });
    expect(screen.queryByRole("button", { name: "Undo" })).not.toBeInTheDocument();
  });

  it("completes a pending delete when the user leaves the board", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const { unmount } = await renderBoard();
    await deleteAcme(user);
    unmount();
    expect(api).toHaveBeenCalledWith("/applications/1", { method: "DELETE", keepalive: true });
  });

  it("puts the card back with an error if the server refuses", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await renderBoard();
    api.mockRejectedValueOnce(Object.assign(new Error("Server said no"), { status: 500 }));
    await deleteAcme(user);
    await act(() => vi.advanceTimersByTimeAsync(6_500));
    expect(await screen.findByText("Acme")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Couldn't delete Acme: Server said no");
  });
});
