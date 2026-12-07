# Keycloak test realm

`realm.json` is a template for the realm: the roles, the five groups, and the two login
clients. It holds **no people and no passwords**, and its addresses say `https://localhost`.

At each start, the `realm-setup` container (`server/resident_expert/realm_setup.py`) makes the
file Keycloak imports. It fills in, from `.env`:

- the address, from `RESIDENTEXPERT_HOST_NAME`
- the first admin, from `RESIDENTEXPERT_FIRST_ADMIN` and `RESIDENTEXPERT_FIRST_ADMIN_PASSWORD`. They join the Admins
  and Approvers groups
- with `./start.sh sample`, the sample's five made-up people, who share `RESIDENTEXPERT_SAMPLE_PASSWORD`

It refuses to start without the address and the first admin, or with a password under 12
characters.

## Before real use

1. Start blank, not with the sample.
2. Add real people in the admin console and put them in groups (Readers, Contributors,
   Approvers, Senior approvers, Admins).
3. Turn on two-factor login.
4. Work through "Before real data goes in" in `docs/OPEN-QUESTIONS.md`.

The Keycloak admin password is not in this repository either. You set it in `.env`. The admin
console is reachable only on the machine running Docker, at http://localhost:8080/admin.

## How long an AI client stays signed in

An AI client asks Keycloak to keep it signed in. The realm allows that within limits: the
sign-in ends after a day without use, and after a week whatever the use. Change
`offlineSessionIdleTimeout` and `offlineSessionMaxLifespan` (both in seconds) to adjust. An
admin can end any one person's sessions from the Keycloak console.

## Changing this file, the address, or a password

Keycloak reads its setup only into an empty database. After editing `realm.json` or changing a
password line in `.env`:

```bash
./start.sh fresh          # or: ./start.sh sample fresh
```

This clears the pages and proposals too. After changing `RESIDENTEXPERT_HOST_NAME`, or changing between
blank and sample, plain `./start.sh` notices and asks before clearing.
