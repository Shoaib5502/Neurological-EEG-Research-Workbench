# Backend security and Neuro Vault (Member 2)

## Repository audit and integration plan

The repository initially contained EEG feature/model scripts, CSV/model artifacts, a Streamlit demo, and scientific provenance/audit documentation (`README.md`, `DATASET_AUDIT.md`, `IMPLEMENTATION_STATUS.md`, `TRAINING_RESULTS.md`, and `data/provided/SOURCE_AUDIT.md`). It had no API service, database, authentication layer, secure report store, federated-learning components, or related tests. Existing model code and the dashboard were retained unchanged. This backend is a separate package under `backend/` and is not an EEG trainer or frontend.

Integration order: (1) introduce standalone FastAPI/SQLAlchemy service and schema, (2) add Argon2id/JWT session auth and least-privilege policies, (3) encrypt patient demographics and generated PDF reports, (4) add signed report integrity, QR retrieval references, audit events, (5) add authenticated Flower adapters and validated, persisted FedAvg rounds, (6) verify API authorization, crypto tamper detection and aggregation with tests. Member 1's recording/prediction references are accepted as opaque strings; no model training is duplicated here.

## Local setup

From the repository root (Python 3.11+):

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows: .venv\\Scripts\\activate
python -m pip install -r backend/requirements.txt
```

Configure secrets in the shell or a local, ignored `.env` file (never commit it):

```bash
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DATA_ENCRYPTION_KEY_B64="$(python -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())')"
export DATABASE_URL="sqlite:///./neuro_vault.db"   # prototype default; PostgreSQL supported
export BOOTSTRAP_ADMIN_EMAIL="admin@example.org"
export BOOTSTRAP_ADMIN_PASSWORD="use-a-unique-password-of-at-least-12-chars"
```

For RSA-4096 OAEP data-key wrapping and RSA-PSS report signatures, generate a local keypair and point the service to it. If setting `RSA_PRIVATE_KEY_PASSWORD`, load it from a secret manager before key generation so the private PEM is encrypted:

```bash
# Optional, inject from a secret manager rather than shell history:
# export RSA_PRIVATE_KEY_PASSWORD=...
python -m backend.security.key_manager --generate --directory .secrets --bits 4096
export RSA_PRIVATE_KEY_PATH="$PWD/.secrets/rsa-private.pem"
export RSA_PUBLIC_KEY_PATH="$PWD/.secrets/rsa-public.pem"
```

Keep `.secrets/`, the database and all env files private; back up encryption keys separately from encrypted data. Losing a data-encryption or RSA private key makes affected records unrecoverable. In production use a managed secret/KMS/HSM and TLS, rotate keys with a planned envelope rewrap, use PostgreSQL, disable automatic schema creation and run Alembic before deployment:

```bash
export DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DB"
export AUTO_CREATE_SCHEMA=false
alembic -c backend/database/alembic.ini upgrade head
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`AUTO_CREATE_SCHEMA` defaults to `true` for an SQLite prototype only. Bootstrap the first admin by setting both bootstrap variables before application startup; later role assignment/user creation is Admin-only. Public self-registration always creates a Researcher and cannot self-select a privileged role. OpenAPI UI is at `/docs`; health check is `/health`.

## Security and data model

- Passwords use Argon2id. HS256 JWTs have 15-minute access and 7-day refresh defaults (override `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`). Refresh rotates the session; logout revokes its database-backed access and refresh pair. Revocation is checked on each authenticated request.
- Roles: **Admin** (user/system/audit and FL administration), **Doctor** (patient/report create/read only for records they created), **Researcher** (opaque deidentified patient listing and federated read/status; no patient demographics or reports). Missing/inaccessible patient resources return 404 to reduce existence disclosure.
- Patient name, date of birth and other supplied demographics are encrypted before persistence. Reports are rendered server-side as PDF and encrypted at rest using AES-256-GCM with a fresh data key and 96-bit nonce per object. RSA-4096 OAEP wraps each data key when an RSA public key is configured; otherwise the prototype wraps it with the 32-byte `DATA_ENCRYPTION_KEY_B64` KEK. RSA-PSS/SHA-256 signatures cover stored report ciphertext, nonce and wrapped key when the private key is configured; verification occurs at retrieval. For production configure both RSA keys; the AES KEK fallback is intended for local development.
- Brain IDs are random UUIDs. QR payloads are `NEURO-BRAIN-ID:<opaque-id>` only—no name, diagnosis, patient ID, token, or report URL. The QR is a locator, not authorization; vault/report requests still require authenticated authorization.
- Audit events cover account/session actions, patient and report operations, and FL client/update/round operations. Audit details exclude patient demographics, report contents, passwords and tokens. Production audit retention, append-only storage, access monitoring and backup are deployment responsibilities.

## API contract summary

All routes are under `/api`; protected routes require `Authorization: Bearer <access_token>` unless noted.

| Method/path | Access | Purpose / response |
|---|---|---|
| `POST /api/auth/register` | Public | `{email,password}`; creates Researcher, returns user ID/role. Password >=12 chars. |
| `POST /api/auth/login` | Public | Returns access token, refresh token, `token_type`, expiry and user. |
| `POST /api/auth/refresh` | Public + refresh token | `{refresh_token}`; rotates session and returns new token pair. |
| `POST /api/auth/logout` | Authenticated | Revokes current login session. |
| `POST /api/auth/users` | Admin | Create user `{email,password,role}` for `admin|doctor|researcher`. |
| `GET /api/auth/users` | Admin | List up to 500 account IDs, emails, roles and active state. |
| `PATCH /api/auth/users/{user_id}` | Admin | Change `role` and/or `is_active`; deactivation revokes sessions. |
| `POST /api/patients` | Doctor/Admin | `{full_name,date_of_birth?,sex?,external_patient_reference?}`; returns opaque patient ID and Brain ID. Demographics encrypted at rest. |
| `GET /api/patients` | Authenticated | Admin/Doctor listing; Researcher sees opaque IDs only. |
| `GET /api/patients/{patient_id}` | Owner Doctor/Admin | Decrypts and returns authorized demographics. |
| `POST /api/vault/brain-id` | Doctor/Admin owner | `{patient_id}`; returns Brain ID associated with that record. |
| `GET /api/vault/{brain_id}` | Doctor/Admin owner | Vault report-history metadata. |
| `GET /api/vault/{brain_id}/qr.png` | Doctor/Admin owner | PNG whose payload contains only the Brain ID. |
| `POST /api/vault/reports` | Doctor/Admin owner | Creates encrypted PDF from `{patient_id,recording_reference,prediction_reference?,model_version,model_output,class_scores?,review_status?}`; responds with report ID. |
| `GET /api/reports/{report_id}` | Doctor/Admin owner | Authenticated, authorized PDF download after signature (if configured) and AEAD verification. |
| `GET /api/federated/status` | Authenticated roles | Round/client/pending counts and explicit aggregation security status. |
| `POST /api/federated/clients` | Admin | Register hospital client; returns client ID and one-time random client token. |
| `POST /api/federated/clients/{client_id}/revoke` | Admin | Disable a client token after compromise. |
| `POST /api/federated/clients/{client_id}/rotate` | Admin | Replace the client token; prior token is immediately invalidated. |
| `POST /api/federated/clients/{client_id}/updates` | Client token in `X-FL-Client-Token` | Submit bounded update, model version, example count and aggregate metrics; raw EEG is not accepted. |
| `POST /api/federated/rounds` | Admin | `{model_version,resulting_version,client_ids?}` aggregates latest unused updates from at least two clients and stores round/version/metrics. |
| `GET /api/federated/rounds` | Authenticated roles | Up to 100 latest round summaries (no individual weights). |
| `GET /api/security/audit-logs` | Admin | Paginated audit events (`limit` <=500, `offset`). |

FastAPI's generated OpenAPI schemas at `/openapi.json` are the source for full field validation details. API request bodies are capped at 2 MB at the application middleware; production proxies should impose an equal or smaller limit.

## Federated learning and honest security boundary

`backend/federated/client.py` exposes a Flower `NumPyClient` adapter whose supplied `local_train` callback reads local hospital data; it returns only model parameters, example count, approved metrics and an application-level client ID/bearer token. `backend/federated/server.py` launches a TLS-protected Flower server with Flower FedAvg. Its strategy validates each submitted client token against the server's `FLOWER_CLIENT_TOKENS_JSON` allowlist, rejects invalid/duplicate clients and malformed/non-finite/oversized/shape-inconsistent updates, then strips credentials before the base FedAvg metrics handling. The server TLS certificate is validated by clients; the Flower gRPC endpoint does not use mutual TLS in this implementation, so the fit-result bearer credential is the client authentication mechanism. Keep tokens random, private, distinct per hospital, out of logs, and transmitted only over TLS.

For a Flower deployment, set `FLOWER_ROOT_CA_PATH` on both server and clients, `FLOWER_SERVER_CERT_PATH` and `FLOWER_SERVER_KEY_PATH` on the server, and inject `FLOWER_CLIENT_TOKENS_JSON` as a secret JSON map from stable client ID to random token (32+ characters). Each client receives `FLOWER_CLIENT_ID` and its matching `FLOWER_CLIENT_TOKEN` from its local secret store. Provide the trusted initial model as a NumPy `.npz` array bundle in `FLOWER_INITIAL_PARAMETERS_PATH`; the server will not let a remote client choose initial global parameters. Run `python -m backend.federated.server`; start each client process through `start_flower_client(local_train, initial_parameters, server_address)` with its hospital-local training callback. The REST simulation separately has Admin-created per-client credentials, validated updates, persisted round/version history and audit logging. No raw EEG is uploaded by either path.

This prototype uses **plain weighted FedAvg**: the central server sees individual updates. There is **no cryptographic secure aggregation, differential privacy, clipping/noise privacy guarantee, or formal poisoning defense**. Validation rejects malformed/non-finite/extreme updates; it does not prove a client's update is honest. Do not describe this as privacy-preserving secure aggregation.

## Member integration points

- **Member 1:** send opaque, stable recording and prediction reference strings to report creation. Current report fields include `recording_reference`, optional `prediction_reference`, `model_version`, `model_output`, and numeric `class_scores`. The API deliberately does not assume a model architecture, label schema, diagnosis, feature format, or training implementation. Confirm the accepted reference format and approved output/score meanings before production integration. The existing `backend.app` EEG engine remains a separate filesystem-backed prototype; it is not yet linked to this API's patient ownership, encryption, or audit database. Do not process identifiable patient data through that service until those controls are integrated.
- **Member 3:** use the auth token pair and roles above; include access bearer token for protected calls. Use patient create/list/detail, Brain ID + QR, PDF report download, FL status/round summaries, and Admin audit endpoints directly. Do not put PII in QR values or browser URLs. Store access tokens using the frontend's approved secure session approach and never log tokens.

## Tests and limitations

Run `PYTHONPATH=. pytest -q tests/test_backend_security.py tests/test_backend_api.py` for crypto, RBAC, token revocation, encrypted report retrieval, QR route, unauthorized access and FedAvg coverage. `GET /api/reports/{id}` returns 404 for another doctor's patient and 403 for Researcher access. EEG processing/model training and React UI remain out of scope. This backend and all model outputs remain research/software prototypes—not medical devices or clinical decision support.
