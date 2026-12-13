# EEG Research Workbench frontend

This React/TypeScript application imports the user's Figma Make frontend. It is a **research prototype** with simulated pages and an experimental real backend workspace; it is not a medical device or an application for patient data. The original Streamlit research demo in `app/` remains separate and unchanged.

## Run

Requires Node.js 20.19+ or 22.12+.

```sh
cd frontend
npm ci
npm run dev
npm run build
npm test
```

Use the prefilled demo credentials to enter. An email containing `admin` reveals the simulated security page. This is not real authentication or authorization. Do not enter real credentials, upload real EEG, or use real patient information. Upload, participant creation, settings, predictions, reports, federation and security events are illustrative; changes are not reliably persisted and no actual signal processing occurs.

## Integration status

The Figma export contains draft API service methods and response types. They are unverified assumptions, not an agreed contract. Live patient-data mode is deliberately disabled in `src/services/api.ts` because several screens contain fixed sample data, the remaining Figma screens contain fixed sample data and have not been integrated or verified. Do not enable live mode for patient information. Backend authorization and record access controls are mandatory; route guards alone do not provide security. The sample QR uses a demo identifier; backend identifiers must be verified to be opaque and non-identifying.

Before integration, obtain and validate Member 1 and 2's API schemas, authentication/session/CSRF policies, patient permissions, file limits, report-download and security requirements. Replace all static and demo values with backend data or explicit unavailable states, add proper error handling and route/end-to-end tests, and perform a security and accessibility review. See `../docs/FRONTEND_PLAN.md` and the root README for research limitations. **No model in this repository is clinically validated.**

Backend integration blockers and contract review: see `../docs/FRONTEND_BACKEND_INTEGRATION_REVIEW.md`.

## Optional synthetic EEG engine integration

The merged EEG engine may be exercised **only with synthetic EEG** in a trusted local development environment. Its current API does not enforce authentication or record-level access; it stores uploaded files. Never expose it publicly or send patient recordings, identifying metadata or credentials. This feature is disabled by default.

Run the EEG engine separately using the setup instructions in `docs/API_CONTRACT.md` from the merged backend, then copy `.env.example` to `.env.local` and configure `API_PROXY_TARGET` to the trusted local engine and `VITE_ENABLE_SYNTHETIC_EEG_ENGINE=true`. Restart Vite, sign into the simulated UI, and open Upload EEG. The opt-in workflow calls `/api/models`, `/api/eeg/upload`, `/api/eeg/preprocess` and `/api/predict` using same-origin requests through the Vite proxy. It does not authenticate, does not link to patient records, and uses `save: false` for predictions; the backend still stores recordings. EDF, BDF and FIF are accepted by this interface; the provisional 50 MiB client limit is not a claim about backend limits. The rest of the app remains simulated.

The security and EEG backend PRs are merged, but their services are separate. Safe patient-data integration requires backend authentication and record authorization across both services, a unified API contract, and real end-to-end security testing.

## Experimental security backend workspace

The separate **Backend workspace** navigation entry connects to the Member 2 security API. Configure `SECURITY_API_PROXY_TARGET` in `frontend/.env.local` to the trusted security API server and run Vite. The server-side proxy rewrites `/security-api/*` to `/api/*`, keeping the browser on the same origin. The existing `API_PROXY_TARGET` is reserved for the separate EEG service; run the services on different ports. Production requires a correspondingly configured secure same-origin reverse proxy, TLS, and a full security review.

Open `/live` directly or use the backend workspace link on the demo sign-in screen, then sign in with a backend test account. Real backend login uses an in-memory access token, cleared on page navigation or refresh; the backend logout button revokes the session. Session refresh is not implemented. The workspace supports participant listing and registration, authorized details and report-history, authorized QR and PDF retrieval, federated status/rounds, and admin audit events. Other Figma pages are still simulated. This is experimental: use test data only, and do not treat this as a completed or independently verified patient-data integration. The EEG service remains separate and unauthenticated.

A local integration smoke test exercised the security backend through the Vite proxy with synthetic test data: login, patient creation/list/detail, report creation/history, QR and PDF retrieval, federated status/rounds, audit and logout/revocation. It was an HTTP test, not a browser or full security assessment.
