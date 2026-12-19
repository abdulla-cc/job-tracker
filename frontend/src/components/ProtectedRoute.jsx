/**
 * ProtectedRoute — wraps pages that require authentication.
 *
 * If the user isn't logged in, redirect to /login.
 * If they are, render the child component.
 */

import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, initializing, user, logout } = useAuth();

  // Still asking the server whether the session cookie is valid
  if (initializing) {
    return (
      <div role="status" className="min-h-screen flex items-center justify-center text-sm text-gray-500">
        Loading…
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (user?.is_demo) {
    return (
      <>
        <div role="note" className="demo-banner">
          You're in a demo with sample data. It resets after a day, and AI features are off.{" "}
          <Link to="/login" onClick={logout}>Create a free account</Link>
        </div>
        {children}
      </>
    );
  }

  return children;
}
