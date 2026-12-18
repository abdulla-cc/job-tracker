import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function apiProxy() {
  return {
    "/api": {
      target: process.env.API_PROXY_TARGET || "http://localhost:8000",
      changeOrigin: true,
      rewrite: (p) => p.replace(/^\/api/, ""),
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  // The app calls /api/*; forward it to the backend, dropping the /api prefix.
  // This mirrors the rewrite rule on Render and the nginx proxy in Docker.
  server: { proxy: apiProxy() },
  preview: { proxy: apiProxy() },
});
