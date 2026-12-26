# Upgrade & Installation Guide

What changed in this version, and what to do for a **new installation** or an **existing environment**.

## What changed

| Area | Change |
| :--- | :--- |
| Sign-in | Optional single sign-on through Keycloak / OpenID Connect. Off until `OIDC_ISSUER` is set. |
| Members | New email field. It links a sign-in account to an existing member, so tasks stay with their owner. English names must be unique. Renaming one now updates that member's tasks. |
| Settings | Settings saved in the admin page are stored in `instance/settings.env`, next to the database, and no longer in `.env`. |
| Projects page | The default status filter is "הכל למעט הושלם" (all except done). |
| Personal report | Shows only tasks assigned to the person, not every task of the projects they lead. |
| Project leaders | Filtering by a leader shows the projects they lead, as before. A switch above the projects narrows it to their own tasks. Print follows the switch (`led=1` in the link); a plain `/print?member=` link lists only the person's own tasks. |
| Search | Finds tasks by a member's Hebrew name, also in the MCP tools `list_tasks` and `search_tasks`. |
| Print | Shows dates, priority, all project teams and the active filters. Follows search and archive mode. |
| Teams | Deleting a team works again. Members who belong only to that team are deleted with it; the confirmation says so. |
| JSON backup | Restore now brings back checklists and comments too. |
| Task input | Invalid dates, statuses, teams and hours are rejected with an error message. |
| Dependencies | New Python package: `Authlib`. |

## Settings to know

Every setting can be an environment variable, a line in `.env`, or a line in `instance/settings.env`.
`instance/settings.env` wins over the other two. The full list is in the [README](README.md#-configuration-env).

| Setting | When it is needed |
| :--- | :--- |
| `OIDC_ISSUER` | To turn sign-in on. Realm URL: `https://keycloak.example.com/realms/my-realm` |
| `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | With `OIDC_ISSUER` |
| `PUBLIC_URL` | Behind a proxy or OpenShift Route that terminates TLS: `https://teamtasks.example.com` |
| `SESSION_COOKIE_SECURE=1` | When users open the site over HTTPS |
| `REQUESTS_CA_BUNDLE` | When Keycloak uses an internal certificate authority: path of a PEM file inside the container, e.g. `/app/instance/ca.pem`. Set it as an environment variable. It replaces the default list, so include every CA the site needs. |
| `MCP_API_KEY` | Recommended. Sign-in does not cover `/mcp`, which stays open while the key is empty. |

Sign-in settings are read at startup: restart after changing them. `MCP_API_KEY` takes effect immediately.

## New installation

1. Install as described in the [README](README.md#-deployment), [Docker guide](README-DOCKER.md) or [Helm chart](helm/teamtasks/README.md). Keep `/app/instance` and `/app/uploads` on persistent storage.
2. Open the site and create teams and members in the admin page.
3. Set `MCP_API_KEY` if the site is reachable by others.
4. To use sign-in, continue with [Turning sign-in on](#turning-sign-in-on).

## Existing environment

The database is upgraded automatically at first start: two empty columns are added to the members table. Tasks, projects and members are not changed.

1. **Back up** the `instance` and `uploads` folders.
2. **Save the old settings.** Earlier versions kept admin-page settings (AI provider, keys, `MCP_API_KEY`) in `/app/.env` *inside the container*, which is lost when the container is replaced. Before upgrading, copy the file out:

   ```bash
   docker cp teamtasks:/app/.env old-settings.env            # Docker
   oc exec deployment/teamtasks -- cat /app/.env > old-settings.env   # OpenShift
   ```

   "No such file" means nothing was saved there. The file holds keys: keep it private and delete it when done.
3. **Upgrade** the image, or the code plus `pip install -r requirements.txt`. In an offline network, mirror the `Authlib` package or the new image first.
4. **Put the old settings back** in `instance/settings.env`, on the persistent volume. Copy only the lines you still need, then restart.
5. **Check** that the site opens, tasks are in place and the AI and MCP settings are right in the admin page.
6. **Look for duplicate English names** in the admin page. Older versions allowed two members with the same English name; tasks cannot tell them apart. Rename one, then check who each of their tasks belongs to, because the rename moves the shared tasks to the new name.
7. Sign-in stays off until you turn it on.

**Going back:** the previous version ignores the new columns, so it can run on the upgraded database. Sign-in is then off and the site is open to everyone who can reach it.

## Turning sign-in on

Do this in order. Adding the emails first means everyone is linked on their first sign-in.

1. In the admin page, set the **email** of every member, exactly as it appears in Keycloak / Active Directory. Upper and lower case do not matter.
2. In Keycloak, create a confidential OpenID Connect client with the standard flow:
   - Valid redirect URI: `<site>/auth/callback`
   - Valid post logout redirect URI: `<site>/`
3. Make sure Keycloak marks the emails as **verified**. For users that come from Active Directory, turn on *Trust Email* in the LDAP federation settings. Without it accounts are not linked. `OIDC_REQUIRE_VERIFIED_EMAIL=0` skips this check; use it only when users cannot edit their own email.
4. Set the `OIDC_*` settings, `PUBLIC_URL` and `SESSION_COOKIE_SECURE`, and restart.
5. Sign in and check that your own name appears at the top of the page.

Good to know:

- Someone without a matching email can still use the site and sees a notice with the address to add. After it is added, refreshing the page links them.
- Every signed-in user can open the admin page. There are no separate admin permissions; limit who can use the client in Keycloak if needed.
- Changing a member's email removes the link. The next sign-in with the new email creates it again.
- Locked out? Remove `OIDC_ISSUER` and restart; the site is open again until you set it back.

## If something does not work

| Symptom | Check |
| :--- | :--- |
| "שרת ההתחברות לא זמין כרגע" | The container must reach the `OIDC_ISSUER` address. For certificate errors in the log, set `REQUESTS_CA_BUNDLE`. |
| Keycloak shows "Invalid redirect uri" | `PUBLIC_URL` and the redirect URI in the client must match, including `https`. |
| Sign-in returns "ההתחברות לא הושלמה" | Client secret, and that the site is opened at the `PUBLIC_URL` address. With `SESSION_COOKIE_SECURE=1` the site must be opened over HTTPS. |
| "עוד לא מקושר לחבר צוות" | The member's email in the admin page, and that Keycloak marks it as verified. |
| An AI agent gets 401 from `/mcp` | It must send `Authorization: Bearer <MCP_API_KEY>`. |
