import { StrictMode } from "react";
import { MotionConfig } from "framer-motion";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "@fontsource-variable/inter/wght.css"; // self-hosted: no Google Fonts request
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {/* Skip framer-motion movement when the OS asks for reduced motion */}
    <MotionConfig reducedMotion="user">
      <App />
    </MotionConfig>
  </StrictMode>
);
