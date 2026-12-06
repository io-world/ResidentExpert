# Keycloak test realm

`realm.json` sets up a realm for trying ResidentExpert on your own machine: the roles, the five
groups, the two login clients, and five test users.

## Warning: the test logins are public

The five test users (maria, jon, sam, rita, ada) and their passwords are written in
`realm.json`, and this repository is public. Treat them as known to everyone.

They are safe only because the Docker setup binds Keycloak to `127.0.0.1`, so it can be reached
from your machine and nowhere else.

**Before running this anywhere other people can reach:**

1. Delete the five test users, or give each one a new password.
2. Create real users and add them to groups (Readers, Contributors, Approvers, Senior
   approvers, Admins).
3. Turn on two-factor login.
4. Work through "Before real data goes in" in `docs/OPEN-QUESTIONS.md`.

The Keycloak admin password is not in this repository. You set it yourself in `.env`.

## Changing this file

Keycloak reads `realm.json` only into an empty database. After editing it:

```bash
docker compose down -v
docker compose up --build
```
