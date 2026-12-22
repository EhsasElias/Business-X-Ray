# Business X-Ray AI

## Production roadmap (not implemented)

- Laravel API, MySQL, Redis queue workers; Vue 3 RTL/LTR dashboard.
- Tenant-scoped workspaces, authentication, roles and audit logs.
- URL scan: authorized public HTTP(S) targets only; isolated worker, public IP validation and pinned DNS, redirect validation, private network egress denial, time and size limits. No active exploitation.
- Findings: evidence, severity, confidence, owner, due date, status, history and verification. Financial exposure must distinguish estimates from verified losses.
- Data and code connectors: read-only credentials, encrypted secrets, explicit authorization.
- Impact map, AI recommendations, human-approved fixes, regression tests and reports.
- CI: unit, integration, tenant isolation, SSRF, browser RTL/LTR and accessibility tests.

## Release gates

No production deployment until authentication, tenant isolation, scanner network isolation, persistent audit history and automated tests are verified. Demo data must be explicitly labeled.
