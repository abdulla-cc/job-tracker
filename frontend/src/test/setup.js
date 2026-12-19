import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

// jsdom lacks these browser APIs, which the decorative background and the
// card's animated border use. Stub them; tests don't check the decoration.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
if (typeof SVGElement !== "undefined") {
  SVGElement.prototype.getTotalLength ??= () => 0;
  SVGElement.prototype.getPointAtLength ??= () => ({ x: 0, y: 0 });
}
