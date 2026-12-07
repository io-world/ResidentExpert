# Keycloak test realm

`realm.json` is a template for the realm: the roles, the five groups, the two login clients,
and five test people (maria, jon, sam, rita, ada). It holds **no passwords**, and its addresses
say `https://localhost`.

At each start, the `realm-setup` container (`server/resident_expert/realm_setup.py`) makes the
file Keycloak imports. It fills in two things from `.env`:

- the address, from `RE_HOST_NAME`
- one password for all five test people, from `RE_TEST_PASSWORD`

It refuses to start without both, or with a password under 12 characters.

## Before real use

1. Delete the five test people. They exist to try the roles.
2. Create real users and add them to groups (Readers, Contributors, Approvers, Senior
   approvers, Admins).
3. Turn on two-factor login.
4. Work through "Before real data goes in" in `docs/OPEN-QUESTIONS.md`.

The Keycloak admin password is not in this repository either. You set it in `.env`. The admin
console is reachable only on the machine running Docker, at http://localhost:8080/admin.

## How long an AI client stays signed in

An AI client asks Keycloak to keep it signed in. The realm allows that within limits: the
sign-in ends after a day without use, and after a week whatever the use. Change
`offlineSessionIdleTimeout` and `offlineSessionMaxLifespan` (both in seconds) to adjust. An
admin can end any one person's sessions from the Keycloak console.

## Changing this file, the address, or the password

Keycloak reads its setup only into an empty database. After editing `realm.json` or changing
`RE_TEST_PASSWORD`:

```bash
./start.sh fresh
```

This clears the pages and proposals too. After changing `RE_HOST_NAME`, plain `./start.sh`
notices and asks before clearing.
