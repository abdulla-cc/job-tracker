import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./ProtectedRoute";
import { useAuth } from "../context/AuthContext";

vi.mock("../context/AuthContext");

const renderAt = (auth) => {
  useAuth.mockReturnValue({ logout: vi.fn(), ...auth });
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/login" element={<p>login page</p>} />
        <Route path="/" element={<ProtectedRoute><p>secret board</p></ProtectedRoute>} />
      </Routes>
    </MemoryRouter>
  );
};

describe("ProtectedRoute", () => {
  it("shows a loading state, not the login page, while the session is being checked", () => {
    renderAt({ initializing: true, isAuthenticated: false });
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.queryByText("login page")).not.toBeInTheDocument();
  });

  it("redirects signed-out visitors to /login", () => {
    renderAt({ initializing: false, isAuthenticated: false });
    expect(screen.getByText("login page")).toBeInTheDocument();
  });

  it("renders the page for a signed-in user, with no demo banner", () => {
    renderAt({ initializing: false, isAuthenticated: true, user: { is_demo: false } });
    expect(screen.getByText("secret board")).toBeInTheDocument();
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
  });

  it("tells demo users they are in a demo", () => {
    renderAt({ initializing: false, isAuthenticated: true, user: { is_demo: true } });
    expect(screen.getByText("secret board")).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(/demo/i);
  });
});
