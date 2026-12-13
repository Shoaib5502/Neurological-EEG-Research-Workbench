# Frontend integration foundation

This is an **incomplete integration preview**, not the Figma implementation or a working patient application. The existing Streamlit demo is separate and unchanged. See `../docs/FRONTEND_PLAN.md` for blockers and the implementation plan.

Requires Node.js 20.19+ or 22.12+:

```sh
cd frontend
npm ci
npm run dev
npm test
npm run build
```

Optional: copy `.env.example` to `.env` and set `API_PROXY_TARGET` to a trusted local backend for the Vite development proxy. Browser requests should use same-origin `/api` paths. Do not put secrets in `VITE_` variables. Production must serve the app and API under a secure same-origin deployment or explicitly configure the agreed security policy.

No login, protected routes, patient data, or endpoints are implemented. Do not use this preview for patient records. Authentication and role checks must be enforced by the backend; client-side route guards are not authorization.
