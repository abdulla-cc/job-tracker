/**
 * App: the root component.
 *
 * - /login, /register: public pages
 * - every other known path: signed-in pages inside AppLayout
 * - anything else: the 404 page
 *
 * AuthProvider wraps everything so any component can use useAuth(), and
 * ErrorBoundary turns a crashing page into a friendly screen.
 */

import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ErrorBoundary from "./components/ErrorBoundary";
import AppLayout from "./components/AppLayout";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import BoardPage from "./pages/BoardPage";
import AnalyzePage from "./pages/AnalyzePage";
import MyCVPage from "./pages/MyCVPage";
import TailorPage from "./pages/TailorPage";
import ApplicationFormPage from "./pages/ApplicationFormPage";
import NotFoundPage from "./pages/NotFoundPage";
import "./App.css";

const signedIn = (page) => <AppLayout>{page}</AppLayout>;

function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route path="/" element={signedIn(<BoardPage />)} />
            <Route path="/analyze" element={signedIn(<AnalyzePage />)} />
            <Route path="/cv" element={signedIn(<MyCVPage />)} />
            <Route path="/tailor/:id" element={signedIn(<TailorPage />)} />
            <Route path="/applications/new" element={signedIn(<ApplicationFormPage />)} />
            <Route path="/applications/:id/edit" element={signedIn(<ApplicationFormPage />)} />

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  );
}

export default App;
