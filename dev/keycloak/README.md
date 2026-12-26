# Local Keycloak for sign-in tests

```bash
docker compose -f dev/keycloak/docker-compose.yml up -d
```

Add to the project `.env` and restart the site:

```
OIDC_ISSUER=http://localhost:8180/realms/teamtasks
OIDC_CLIENT_ID=teamtasks
OIDC_CLIENT_SECRET=local-test-only
```

| Account | Password | Email |
| :--- | :--- | :--- |
| `david` | `local-test` | `david@example.test` |
| `michal` | `local-test` | `michal@example.test` |

To link an account, set the same email on a team member in the admin page.
Open the site at `http://localhost:5000` (not `127.0.0.1`), the address registered in the realm.

Keycloak admin console: http://localhost:8180 (`admin` / `local-admin`).
Stop and remove: `docker compose -f dev/keycloak/docker-compose.yml down`, and delete the `OIDC_*` lines from `.env`.
