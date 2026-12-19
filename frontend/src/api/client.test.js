import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, apiList, fetchSession, login, logoutRequest } from "./client";

const json = (body, status = 200, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers });

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
});

describe("api()", () => {
  it("calls the same-origin /api prefix with the CSRF header and parses JSON", async () => {
    fetch.mockResolvedValue(json({ ok: true }));
    expect(await api("/applications")).toEqual({ ok: true });
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("/api/applications");
    expect(options.headers["X-Requested-With"]).toBe("fetch");
  });

  it("returns null for 204 No Content", async () => {
    fetch.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await api("/applications/1", { method: "DELETE" })).toBeNull();
  });

  it("throws the server's detail message on errors", async () => {
    fetch.mockResolvedValue(json({ detail: "Nope" }, 400));
    await expect(api("/x")).rejects.toThrow("Nope");
  });

  it("joins FastAPI validation messages", async () => {
    fetch.mockResolvedValue(json({ detail: [{ msg: "too short" }, { msg: "bad email" }] }, 422));
    await expect(api("/x")).rejects.toThrow("too short; bad email");
  });

  it("explains a cold start when the host answers 503 with no JSON", async () => {
    fetch.mockResolvedValue(new Response("<html>waking</html>", { status: 503 }));
    await expect(api("/x")).rejects.toThrow(/waking up/);
  });

  it("explains a network failure", async () => {
    fetch.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api("/x")).rejects.toThrow(/Could not reach the server/);
  });

  it("sends the user to /login on 401", async () => {
    fetch.mockResolvedValue(json({ detail: "expired" }, 401));
    const location = { pathname: "/", href: "/" };
    vi.stubGlobal("location", location);
    await expect(api("/x")).rejects.toThrow("Unauthorized");
    expect(location.href).toBe("/login");
  });
});

describe("apiList()", () => {
  it("reads the total from X-Total-Count, falling back to the page length", async () => {
    fetch.mockResolvedValueOnce(json([{ id: 1 }], 200, { "X-Total-Count": "7" }));
    expect(await apiList("/applications")).toEqual({ items: [{ id: 1 }], total: 7 });
    fetch.mockResolvedValueOnce(json([{ id: 1 }, { id: 2 }]));
    expect((await apiList("/applications")).total).toBe(2);
  });
});

describe("login()", () => {
  it("posts form-encoded credentials and surfaces a wrong-password error", async () => {
    fetch.mockResolvedValue(json({ detail: "Incorrect email or password" }, 401));
    await expect(login("a@b.co", "pw")).rejects.toThrow("Incorrect email or password");
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("/api/auth/login");
    expect(options.body).toContain("username=a%40b.co");
  });
});

describe("fetchSession()", () => {
  it("returns the user, or null for 401 without retrying", async () => {
    fetch.mockResolvedValueOnce(json({ id: 1 }));
    expect(await fetchSession()).toEqual({ id: 1 });
    fetch.mockResolvedValueOnce(json({ detail: "x" }, 401));
    expect(await fetchSession()).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("retries while the server wakes up (5xx or network error)", async () => {
    vi.useFakeTimers();
    fetch
      .mockResolvedValueOnce(new Response("", { status: 502 }))
      .mockRejectedValueOnce(new TypeError("offline"))
      .mockResolvedValueOnce(json({ id: 9 }));
    const pending = fetchSession();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(await pending).toEqual({ id: 9 });
    expect(fetch).toHaveBeenCalledTimes(3);
  });
});

describe("logoutRequest()", () => {
  it("never throws, even offline", async () => {
    fetch.mockRejectedValue(new TypeError("offline"));
    await expect(logoutRequest()).resolves.toBeUndefined();
  });
});
