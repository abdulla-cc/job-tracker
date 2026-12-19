/**
 * ErrorBoundary: if a page throws while rendering, show a friendly screen
 * with a way out instead of unmounting the whole app (a blank white page).
 * React only supports this as a class component.
 */

import { Component } from "react";
import "../pages/NotFoundPage.css";

export default class ErrorBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // No error-reporting service is connected; the console keeps the stack
    console.error("Page crashed:", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <main className="status-page" role="alert">
        <h1>Something went wrong</h1>
        <p>This page hit an unexpected error. Your saved data is safe on the server.</p>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <button className="btn btn-primary" type="button" onClick={() => window.location.reload()}>
            Reload the page
          </button>
          <a className="btn btn-outline" href="/">Back to your board</a>
        </div>
      </main>
    );
  }
}
