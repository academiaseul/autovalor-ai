# 8. Security & privacy architecture

## 8.1 Legal framework (Chile)

| Law | Relevance | Controls |
|---|---|---|
| **Ley 19.628** (personal data), replaced by **Ley 21.719** (new data-protection law, in force from December 2026, with a new Agencia de Protección de Datos Personales and significant fines) | Plates, VINs, owner history, seller contact data and user accounts are personal data when they relate to identifiable people | Legal basis per processing activity, data minimisation, data-subject rights (access, rectification, erasure, portability, objection), processing register, DPIA for history checks, breach notification procedure, DPO role |
| **Ley 21.459** (computer crimes) | Unauthorised access or bypassing technical protections is a crime | Connectors only through authorised means; no CAPTCHA, login or paywall circumvention; legal gate in the DB |
| **Ley 17.336** (intellectual property) | Listing photos and descriptions may be protected; databases as compilations | Store photos only where licensed (`sources.may_store_photos`); link out to the original listing; honour retention limits |
| **Ley 19.496** (consumer protection) | Truthful information about paid services; clear pricing | Plans with VAT included; "potential opportunity" wording; asking vs. sale disclaimer |
| SII electronic invoicing | Every payment needs a boleta or factura | DTE issued via the payment provider or a DTE provider |

## 8.2 Data classification

| Class | Examples | Storage | Access |
|---|---|---|---|
| Public market | Prices, specs, region | Main schema | All services |
| Pseudonymised identifiers | `vin_hash`, `plate_hash` (HMAC-SHA256 with a secret pepper in KMS) | Main schema | All services (cannot be reversed) |
| Restricted identifiers | Clear VIN / plate | `vault` schema, encrypted columns (pgcrypto with KMS key) | Only the `history_worker` DB role; every read audited |
| Third-party history | Owners, accidents, liens | `history_reports` + object storage | User who requested/paid + staff with reason; expires per provider licence |
| Account data | Email, name, payments | Main schema | Owner, support (audited) |
| Conversations | Assistant messages | 90-day retention (`purge_after`) | Owner; anonymised samples for evals only with consent |

Seller personal data (names, phones) from listings is **not stored**. Only the source-side seller id is kept, hashed when it identifies a private person.

## 8.3 Application security

- **AuthN:** Supabase Auth (email OTP, Google); short-lived JWTs verified in FastAPI; refresh-token rotation. Staff accounts require 2FA.
- **AuthZ:** RBAC (user plan, org roles owner/admin/analyst/viewer, staff roles) enforced in API dependencies **and** PostgreSQL row-level security for tenant tables (`dealer_inventory`, `alerts`, `saved_listings`).
- **API keys:** prefix + SHA-256 hash stored; secret shown once; scopes; per-key rate limits; rotation and revocation.
- **Payments:** no card data touches our servers (Flow / Mercado Pago hosted checkout); webhook signature verification; idempotency via `payments (provider, provider_ref)` unique key.
- **Input safety:** Pydantic validation; parameterised SQL (SQLAlchemy); file uploads (CSV/XLSX) scanned, size-limited and parsed in workers; SSRF protection for `analyze-url` (allowlist of enabled source domains only).
- **LLM security:** listing text is treated as untrusted (prompt-injection-resistant system prompt, tools with read-only scopes, no tool can write data or send messages); output numeric-consistency check; no PII is sent to the LLM (plates and VINs are masked before calls).
- **Secrets:** cloud KMS / secrets manager; no secrets in env files in the repo; rotation every 90 days.
- **Transport & storage:** TLS 1.2+; HSTS; encrypted DB, backups and buckets; signed URLs (≤ 24 h) for reports.
- **Abuse:** rate limiting (Redis), bot protection on anonymous valuation endpoints, scraping detection on our own API (we protect our data the way we respect others').

## 8.4 Operations

- **Logging:** structured JSON, request id, user id hash; no PII in logs. Sentry with PII scrubbing.
- **Audit log:** vault reads, source enable/disable, dedup decisions, role changes, data exports.
- **Backups:** daily snapshots + point-in-time recovery (7–14 days), quarterly restore drill. RPO 15 min, RTO 4 h.
- **Vulnerability management:** Dependabot, `pip-audit` / `npm audit` in CI, container image scanning, annual external pentest (before the Enterprise launch).
- **Incident response:** runbook, 72-hour breach notification process under Ley 21.719, user notification templates in Spanish.

## 8.5 Privacy by design in the product

- Free valuations need no account.
- History checks run **only on a user's explicit request**, for a specific vehicle, with a clear purpose notice.
- Dealer sale data is shared only with opt-in (`dealer_inventory.share_sales_data`) and used in aggregate.
- Marketing consent is separate (`users.marketing_opt_in`, default false).
- Account deletion: soft delete, then hard purge within 30 days; aggregated analytics are kept anonymised.
