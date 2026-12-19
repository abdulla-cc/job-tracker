# ADR 0002: httpOnly cookie sessions through a same-origin `/api` proxy

- Status: accepted
- Context: The first version stored the JWT in `localStorage`, readable by any script, so one XSS bug would leak every user's session. It also could not be revoked before expiry.
- Decision:
  - Login sets an httpOnly, Secure, SameSite=Lax cookie. The frontend never handles the token.
  - The frontend calls `/api/*` on its own origin; Render's rewrite rule (Vite proxy in dev, nginx in Docker) forwards to the API.
  - Cookie-authenticated unsafe requests must send `X-Requested-With`, which a cross-site form cannot add (CSRF defence).
  - Each token carries the user's `token_version`; `POST /auth/logout` bumps it, revoking all earlier tokens.
  - The login response body still returns the bearer token so API clients and Swagger keep working.
- Why a proxy instead of cross-site cookies: a cookie set by `onrender.com` API to a different `onrender.com` site is third-party. SameSite=None cookies are increasingly blocked, and would also need CORS with credentials. Same origin avoids all of that.
- Consequences:
  - One more hop (the rewrite) and the SPA needs the rewrite rule configured; this rule lives in the Render dashboard because the Blueprint did not sync routes.
  - Revocation costs one DB read per request (the user row), which is acceptable at this scale.
  - The UI asks `/auth/me` on load, so a 401 on first visit is normal and appears in the browser console.
- Alternatives considered: keep `localStorage` (rejected, XSS exposure); cookie on the API origin with CORS credentials (rejected, third-party cookie issues).
