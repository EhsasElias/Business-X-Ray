# Release status

Implemented local pilot with Vue 3, FastAPI, SQLite, two in-process review threads, login, optional authenticator codes, recovery keys, isolated workspaces, admin/editor/viewer invitations, AI-assisted review, tracking and exports. A restart marks interrupted reviews failed. Start a new review to retry.

## Before a public deployment

- Restrict registration, enforce spend limits and isolate URL acquisition with a separate egress policy and resource budgets. Add TLS, external rate limits, file quarantine, encrypted storage, retention controls, tested restoration and session revocation.
- Add a durable queue and scheduler, shared database and migrations, independent tenant and load tests, and live integration checks. The earlier Laravel/MySQL/Redis design is not implemented.
- Add selected private connectors, automated browser journeys and performance metrics, automated regression runs, email alerts and subscription management. Currently verification is human, alerts are in-app and reports show possible impact without financial loss claims.
- Verify Docker builds and release configuration in the target environment. No hosted deployment is configured.
