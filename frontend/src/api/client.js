/**
 * API client — one place that knows the base URL and attaches the JWT.
 *
 * Every page imports from here instead of calling fetch() directly.
 * This means auth wiring happens once, not per-component.
 */

const getApiBase = () => {
  const envUrl = import.meta.env.VITE_API_URL;
  if (envUrl && envUrl !== "http://localhost:8000") {
    return envUrl.startsWith("http://") || envUrl.startsWith("https://")
      ? envUrl
      : `https://${envUrl}`;
  }
  // When deployed on the web where VITE_API_URL wasn't baked in
  if (
    typeof window !== "undefined" &&
    window.location.hostname !== "localhost" &&
    window.location.hostname !== "127.0.0.1"
  ) {
    return "https://job-tracker-api-ea85.onrender.com";
  }
  return "http://localhost:8000";
};

const API_BASE = getApiBase();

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
  const token = localStorage.getItem("token");

  const headers = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  // Attach JWT if we have one (skip for login/register)
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await request(endpoint, { ...options, headers });

  // Handle 401 — token expired or invalid
  if (response.status === 401) {
    localStorage.removeItem("token");
    // Redirect to login if not already there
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
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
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
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  const data = await readBody(response);
  if (!response.ok) {
    throw new Error(errorMessage(response, data, "Registration failed"));
  }
  return data;
}
