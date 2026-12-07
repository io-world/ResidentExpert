# Using the expert from other machines

ResidentExpert runs one way: on one machine, reached by name over HTTPS. Whoever can reach that
machine by the name in `RESIDENTEXPERT_HOST_NAME` can open the sign-in page. This page covers connecting
from a second computer and what to check when it fails.

**Proven on 2026-12-06,** with the five people who are now the sample's: with the expert on a Mac, maria signed in on the Mac and connected
the Claude desktop app, and jon signed in from a browser on a Windows computer on the same home
network. The Claude app on the second machine has not been tried.

## Before you start: three things to know

1. **Everyone on the network can reach the sign-in page.** Your passwords are what keep them
   out. Don't run it on a network you don't trust, such as a café's.
2. **Each machine has to trust the certificate.** Its private key sits in `caddy/data` on the
   machine running Docker. Anyone who copies that folder could pose as any website to a machine
   that trusts it, so keep the folder to yourself.
3. **Changing the address clears everything.** Keycloak ties its setup to the address, so
   `start.sh` asks before it clears the pages and proposals.

## On the machine running Docker

1. In `.env`, set `RESIDENTEXPERT_HOST_NAME` to a name other machines can find. On a Mac, run
   `scutil --get LocalHostName`, make the answer lower case, and add `.local`
   (`MacBook-Pro` becomes `macbook-pro.local`).
2. Run `./start.sh` and wait for "ResidentExpert is ready." If macOS asks whether Docker may
   accept incoming connections, allow it.
3. Trust the certificate (step 3 in the README), then open `https://macbook-pro.local` and sign
   in, to check it works here first.

## On the second machine

1. **Copy the certificate to it.** The one file is
   `caddy/data/caddy/pki/authorities/local/root.crt`. It holds no secret. The rest of
   `caddy/data` stays where it is.
2. **Trust it.** On Windows, in PowerShell as administrator, in the folder with the file:

   ```powershell
   certutil -addstore -f Root root.crt
   ```

3. **Open `https://macbook-pro.local` in a browser** and sign in.
4. **To connect the Claude app:** open **Setup** in the web app, save the connection text shown
   there as `.mcp.json` in a new folder, quit and reopen the Claude app, start a **Local**
   session in that folder in the Code tab, approve the `support-expert` server, and click
   **Connect**.

## If something goes wrong

| What you see | Likely cause | Fix |
|---|---|---|
| `start.sh` says lines in `.env` are empty or missing | A required line is not filled in | See `.env.example` |
| "ResidentExpert did not start" | The address is missing, or the password is under 12 characters | Fix the line in `.env` |
| Docker says port 443 is already in use | Another program on that machine serves HTTPS | Stop it |
| The browser warns that the connection is not private | The certificate is not trusted on that machine, or the browser was not restarted | Trust it, then quit and reopen the browser |
| The second machine cannot find the name | It cannot see the first machine by name | On Windows, add a line to `C:\Windows\System32\drivers\etc\hosts` (as administrator) with the first machine's network address, for example `192.168.1.20 macbook-pro.local`. On a Mac, `ipconfig getifaddr en0` shows the address |
| It finds the name but cannot connect | A firewall, or the two machines are on different networks (a guest Wi-Fi or a VPN, for example) | On the Mac: System Settings, Network, Firewall, Options, and allow Docker. Put both on the same network |
| "Site can't be reached" right after starting | It had not finished starting | Wait for "ResidentExpert is ready." and reload |
| Keycloak says "Invalid username or password" with the password from `.env` | The password line was changed after the last fresh start | Start again with `fresh` |
| Sign-in shows "Invalid parameter: redirect_uri" | The address changed and the old data was kept | `./start.sh fresh` |
| Sign-in works in the browser, the Claude app still says "Couldn't sign in" | Check the address in `.mcp.json` starts with `https://` and matches the web app's. Otherwise not known | On Windows, look in `%APPDATA%\Claude\logs\main.log` for lines naming `support-expert` |
| `/admin` on port 8443 says "Not available here" | Intended. The admin console is not offered to other machines | Use `http://localhost:8080/admin` on the machine running Docker |

To quickly check from Windows whether the name and the port work, in PowerShell:

```powershell
ping macbook-pro.local
Test-NetConnection macbook-pro.local -Port 443
```

## When you are done

On a machine that no longer needs it, remove the certificate trust.

- **Mac:** open Keychain Access, choose System, find "Caddy Local Authority", and delete it.
- **Windows:** run `certmgr.msc`, open Trusted Root Certification Authorities, Certificates,
  find "Caddy Local Authority", and delete it.

To close the expert to the network again, set `RESIDENTEXPERT_HOST_NAME=localhost` in `.env` and run
`./start.sh`. It asks before clearing the data.
