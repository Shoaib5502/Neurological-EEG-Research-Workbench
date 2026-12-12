> Update: The Figma Make source was subsequently provided through Google Drive and imported into `frontend/`. It is deliberately demo-only pending the contracts and verification described below. See `frontend/README.md`.

# Frontend implementation plan and integration blockers

## Repository assessment

The existing `app/streamlit_app.py` is a standalone feature-to-model research demo, operating on synthetic rows or an unverified supplied feature table. It does not accept raw EDF or expose an HTTP API. The repository has no React application, authentication service, database, or endpoints specified in the request. No project PPT or IEEE report was found. Preserve the Streamlit demo and its prominent research-only limitations.

The supplied link points to a Figma Make project. The available Figma file API rejected it as an unsupported file type, so the design and generated code could not be inspected. The current frontend is a provisional integration landing page, **not a reproduction of that design**.

## Required inputs

1. Export/share the Figma Make source (or a Figma Design file with accessible frames and assets) and provide the PPT and IEEE report.
2. Member 1: provide an OpenAPI specification or examples for upload, preprocessing, recording signal preview, prediction, model metadata, accepted file formats and limits, progress/status and error schemas.
3. Member 2: provide contracts for login/logout/session, role permissions, patient CRUD/history, reports and authenticated PDF retrieval, Brain ID/QR payload, federation, audit logs and dashboard aggregates. Confirm registration/password reset availability, CSRF/session policy, and test accounts with non-sensitive data.

Endpoint names alone do not specify methods of authentication, request bodies, response shapes, access permissions or error handling. Do not assume any of these or expose real patient data in a mock. Do not encode patient information in QR codes. Agree on deployment and privacy/security requirements before integrating real data.

## Phased delivery

1. Review source designs and documentation; map screens, responsive states and accessibility requirements. Agree on API contracts with both members.
2. Implement authentication/session recovery, protected navigation and role-based presentation using the agreed contract. Backend remains responsible for authorization. Avoid persistent browser storage of credentials.
3. Implement dashboard and patient flows against documented services, with loading, empty, permission and failure states.
4. Implement validated upload with progress and backend preprocessing; render only server-provided EEG samples and quality metadata. Never process recordings in the browser.
5. Implement prediction, reports and vault retrieval, with research-only warnings, authenticated downloads and non-identifying QR payloads.
6. Implement federation and security views using confirmed status data; identify simulated participants and do not claim unverified controls.
7. Add unit, accessibility and browser integration tests against contract-compliant test services; run route and end-to-end tests with the backend, then review with both backend owners.

The current foundation provides Vite/React/TypeScript, a centralized Axios instance, safe generic errors and a development proxy only. It intentionally does not invent backend schemas, mock patient data, claim security controls, or present static pages as integrated features.
