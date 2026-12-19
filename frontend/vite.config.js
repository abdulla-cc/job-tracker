import { defineConfig } from "vitest/config";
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
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.js",
    include: ["src/**/*.test.{js,jsx,ts,tsx}"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{js,jsx,ts,tsx}"],
      exclude: ["src/**/*.test.*", "src/test/**", "src/components/ui/**", "src/main.*"],
      reporter: ["text-summary", "json-summary", "lcov"],
    },
  },
  server: { proxy: apiProxy() },
  preview: { proxy: apiProxy() },
});
