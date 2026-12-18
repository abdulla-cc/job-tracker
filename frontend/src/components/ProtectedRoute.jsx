/**
 * ProtectedRoute — wraps pages that require authentication.
 *
 * If the user isn't logged in, redirect to /login.
 * If they are, render the child component.
 */

import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, initializing } = useAuth();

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

  return children;
}
