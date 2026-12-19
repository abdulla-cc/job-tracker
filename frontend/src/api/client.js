/**
 * API client: one place that knows the base URL and the session rules.
 *
 * Every page imports from here instead of calling fetch() directly.
 * This means auth wiring happens once, not per-component.
 */

// The API is reached through the site's own address: Render's static site, Vite's dev
// server and the Docker nginx all forward /api/* to the backend. Because that is
// same-origin, the browser keeps the httpOnly session cookie for us and no script
// ever handles the login token.
const API_BASE = "/api";

// Cookie-authenticated writes must carry this header (the server's CSRF check);
// a form on another website cannot add it.
const CSRF_HEADERS = { "X-Requested-With": "fetch" };

// Free Render instances sleep when idle; the first request can fail or take ~1 min.
const WAKE_HINT =
  "The server may be waking up after being idle (up to a minute). Please try again shortly.";

/** fetch() that turns a network failure into a readable error. */
async function request(endpoint, options) {
  try {
    return await fetch(`${API_BASE}${endpoint}`, options);
  } catch {
    throw new Error(`Could not reach the server. ${WAKE_HINT}`);
  }
}

/** Parse a response body as JSON, or return null if it is empty or not JSON
 * (e.g. an HTML error page from the host during a cold start). */
async function readBody(response) {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

/** Build a readable message from a failed response. */
function errorMessage(response, data, fallback) {
  const detail = data?.detail;
  // FastAPI validation errors (422) send a list of {loc, msg} objects
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg).join("; ");
  }
  if (typeof detail === "string") return detail;
  if ([502, 503, 504].includes(response.status)) return WAKE_HINT;
  return `${fallback} (HTTP ${response.status})`;
}

/** Authenticated request: returns the parsed body and the raw response. */
async function authedRequest(endpoint, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...CSRF_HEADERS,
    ...options.headers,
  };

  const response = await request(endpoint, { ...options, headers });

  // 401: the session expired or was revoked
  if (response.status === 401) {
    if (window.location.pathname !== "/login") {
      window.location.href = "/login";
    }
    throw new Error("Unauthorized");
  }

  // 204 No Content (DELETE responses)
  if (response.status === 204) {
    return { data: null, response };
  }

  const data = await readBody(response);

  // Throw on non-2xx responses so components can catch errors
  if (!response.ok) {
    const error = new Error(errorMessage(response, data, "Something went wrong"));
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return { data, response };
}

/**
 * Make an authenticated API call.
 *
 * @param {string} endpoint - e.g. "/applications" or "/auth/login"
 * @param {object} options - fetch options (method, body, etc.)
 * @returns {Promise<any>} - parsed JSON response
 */
export async function api(endpoint, options = {}) {
  return (await authedRequest(endpoint, options)).data;
}

/**
 * GET a paged list. Returns { items, total }, where total comes from the
 * X-Total-Count header: the number of matches before limit/offset.
 */
export async function apiList(endpoint) {
  const { data, response } = await authedRequest(endpoint);
  const header = response.headers.get("X-Total-Count");
  return { items: data, total: header === null ? data.length : Number(header) };
}

/**
 * Login helper — sends form-encoded data (OAuth2 spec).
 */
export async function login(email, password) {
  const formData = new URLSearchParams();
  formData.append("username", email);  // OAuth2 spec: email goes in "username"
  formData.append("password", password);

  const response = await request("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", ...CSRF_HEADERS },
    body: formData.toString(),
  });

  const data = await readBody(response);
  if (!response.ok) {
    throw new Error(errorMessage(response, data, "Login failed"));
  }
  return data;
}

/**
 * Register helper — sends JSON.
 */
export async function register(email, password) {
  const response = await request("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...CSRF_HEADERS },
    body: JSON.stringify({ email, password }),
  });

  const data = await readBody(response);
  if (!response.ok) {
    throw new Error(errorMessage(response, data, "Registration failed"));
  }
  return data;
}

/** Start a throwaway, pre-filled demo account (the server sets the cookie). */
export async function demoLogin() {
  const response = await request("/auth/demo", { method: "POST", headers: CSRF_HEADERS });
  const data = await readBody(response);
  if (!response.ok) throw new Error(errorMessage(response, data, "Could not start the demo"));
  return data;
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Who is signed in? Returns the user, or null when there is no valid session.
 *
 * Unlike api(), a 401 here is a normal answer, not a reason to redirect. If the
 * server is still waking up (network error or 5xx) it retries a few times
 * before giving up, so a cold start doesn't look like being signed out.
 */
export async function fetchSession() {
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      const response = await request("/auth/me", { headers: CSRF_HEADERS });
      if (response.ok) return await readBody(response);
      if (response.status < 500) return null;
    } catch {
      // network error: fall through and retry
    }
    await wait(3000);
  }
  return null;
}

/** End the session on the server (clears the cookie, revokes the token). */
export async function logoutRequest() {
  try {
    await request("/auth/logout", { method: "POST", headers: CSRF_HEADERS });
  } catch {
    // Offline: the local state is cleared anyway; the cookie expires on its own
  }
}
