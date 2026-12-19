/**
 * NotFoundPage: shown for any URL the app doesn't know.
 * Without it, an unknown path rendered an empty white page.
 */

import { Link } from "react-router-dom";
import usePageTitle from "../hooks/usePageTitle";
import "./NotFoundPage.css";

export default function NotFoundPage() {
  usePageTitle("Page not found");
  return (
    <main className="status-page">
      <p className="status-page-code">404</p>
      <h1>Page not found</h1>
      <p>The page you were looking for doesn't exist or has moved.</p>
      <Link className="btn btn-primary" to="/">Back to your board</Link>
    </main>
  );
}
