# EEG Research Workbench frontend

This React/TypeScript application imports the user's Figma Make frontend. It is a **simulation-only prototype**, not a medical device or an application for patient data. The original Streamlit research demo in `app/` remains separate and unchanged.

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

The Figma export contains draft API service methods and response types. They are unverified assumptions, not an agreed contract. Live mode is deliberately disabled in `src/services/api.ts` because several screens contain fixed sample data, no backend is present in this repository, and authorization, file upload, secure sessions, PDF retrieval, QR payloads and auditability have not been verified. Do not enable live mode for patient information. Backend authorization and record access controls are mandatory; route guards alone do not provide security. The sample QR uses a demo identifier; backend identifiers must be verified to be opaque and non-identifying.

Before integration, obtain and validate Member 1 and 2's API schemas, authentication/session/CSRF policies, patient permissions, file limits, report-download and security requirements. Replace all static and demo values with backend data or explicit unavailable states, add proper error handling and route/end-to-end tests, and perform a security and accessibility review. See `../docs/FRONTEND_PLAN.md` and the root README for research limitations. **No model in this repository is clinically validated.**

Backend integration blockers and contract review: see `../docs/FRONTEND_BACKEND_INTEGRATION_REVIEW.md`.
