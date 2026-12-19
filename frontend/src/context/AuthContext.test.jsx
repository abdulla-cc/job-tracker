import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider, useAuth } from "./AuthContext";
import * as client from "../api/client";

vi.mock("../api/client");

function Probe() {
  const { user, initializing, isAuthenticated, login, logout, error } = useAuth();
  if (initializing) return <p>initializing</p>;
  return (
    <div>
      <p>{isAuthenticated ? `signed in as ${user.email}` : "signed out"}</p>
      {error && <p role="alert">{error}</p>}
      <button onClick={() => login("a@b.co", "pw").catch(() => {})}>login</button>
      <button onClick={logout}>logout</button>
    </div>
  );
}

const renderProbe = () => render(<AuthProvider><Probe /></AuthProvider>);

describe("AuthContext", () => {
  it("asks the server who is signed in, and waits for the answer", async () => {
    client.fetchSession.mockResolvedValue({ id: 1, email: "a@b.co" });
    renderProbe();
    expect(screen.getByText("initializing")).toBeInTheDocument();
    expect(await screen.findByText("signed in as a@b.co")).toBeInTheDocument();
  });

  it("is signed out when there is no session, and clears a legacy localStorage token", async () => {
    localStorage.setItem("token", "old");
    client.fetchSession.mockResolvedValue(null);
    renderProbe();
    expect(await screen.findByText("signed out")).toBeInTheDocument();
    expect(localStorage.getItem("token")).toBeNull();
  });

  it("login then loads the user; a failed login shows the error and stays signed out", async () => {
    client.fetchSession.mockResolvedValueOnce(null).mockResolvedValueOnce({ id: 1, email: "a@b.co" });
    client.login.mockResolvedValueOnce({});
    renderProbe();
    await screen.findByText("signed out");
    await userEvent.click(screen.getByText("login"));
    expect(await screen.findByText("signed in as a@b.co")).toBeInTheDocument();

    client.logoutRequest.mockResolvedValue();
    await userEvent.click(screen.getByText("logout"));
    expect(await screen.findByText("signed out")).toBeInTheDocument();
    expect(client.logoutRequest).toHaveBeenCalled();

    client.login.mockRejectedValueOnce(new Error("Incorrect email or password"));
    await userEvent.click(screen.getByText("login"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
  });

  it("treats login as failed if the session cannot be started afterwards", async () => {
    client.fetchSession.mockResolvedValue(null);
    client.login.mockResolvedValue({});
    renderProbe();
    await screen.findByText("signed out");
    await userEvent.click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/session could not be started/));
  });
});
