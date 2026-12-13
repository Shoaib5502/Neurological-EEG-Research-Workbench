> Update: Both backend PRs have now merged. The frontend has an experimental separate security backend workspace; end-to-end validation and unified authorization remain outstanding. See `frontend/README.md`.

# Frontend/backend integration review

This branch restores the Figma frontend as a **demo-only** application. It does not claim a live or verified integration. Reviewed proposed backend code at Member 2 PR #2 commit `f32d5d0a3a67f8d5b2329468a56cc46e2d507c8f` and Member 1 PR #3 commit `a72587b62dbc3a13e6617201c0093cc191f76204`; PR #3 has since merged; PR #2 remains open as of the latest review. Their contents can change. The branch base predates the EEG backend merge.

## Blocking issues to resolve together

1. The two PRs define different FastAPI entry points (`backend.main:app` and `backend.app:app`) and both add `backend/main.py`. They must be reconciled and deployed behind a documented, same-origin API before end-to-end testing.
2. EEG upload, preprocessing, prediction and retrieval in PR #3 do not declare authentication or record-level authorization. PR #2's patient/report routes enforce authentication and role/ownership checks. An authenticated frontend route is **not** protection for an unauthenticated API. Backend owners must protect the EEG service and agree how recording/prediction IDs map to authorized patients before patient data is permitted.
3. PR #2's application middleware rejects request bodies over 2 MB, while the Figma upload UI assumes 500 MB. Owners must agree on upload formats (including multi-file formats), size limits, validation, proxy limits and streaming/storage behavior. Do not simply bypass the limit.
4. Contracts differ from the Figma draft services. Examples: auth returns `access_token` and `refresh_token`, not `accessToken`; patient fields are `full_name`, `date_of_birth` and opaque IDs, rather than the demo's age-band schema; `GET /api/reports/{id}` returns a PDF, not report JSON; upload and prediction use snake_case fields and EEG metadata. Federated round creation requires a request body. Dashboard summary and generic report-list endpoints are not defined in the reviewed backend contract. No UI should silently substitute demo data for real results.
5. Agree on session architecture (token storage, refresh, revocation, CSRF where applicable, expiry, TLS and XSS mitigation), CORS/proxy configuration, supported role permissions and audit handling. Do not ship the Figma demo's `sessionStorage` credentials as an approved production security design.
6. Confirm authorized signal-preview, patient recording history, report history and dashboard aggregation contracts. Missing endpoints should be visibly unavailable, not invented.

## Required verification

After both backend owners reconcile the services and contracts, implement typed adapters against the actual schemas and test login/logout/expiry, role and record isolation, upload validation and progress, preprocessing and prediction, report and QR retrieval, federated and audit endpoints, failures and unavailable states. Use non-sensitive synthetic fixtures and run integration/browser/accessibility/security tests against the combined deployment. Keep the research-only disclaimer and never present synthetic output as a patient recording. No model here is validated for clinical use.

An optional synthetic-only development workflow now calls the merged EEG engine through the same-origin Vite proxy. It is disabled by default and is not an authenticated patient-data integration. See `frontend/README.md`.
