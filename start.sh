#!/bin/bash
# Starts ResidentExpert.
#
#   ./start.sh          start it
#   ./start.sh fresh    clear the pages, proposals and Keycloak's data, then start
#
# It runs in this window and prints "ResidentExpert is ready." when it is up.
# Stop it with Ctrl+C. The certificate in caddy/data is never cleared.

set -e
cd "$(dirname "$0")"

FRESH="${1:-}"
if [ -n "$FRESH" ] && [ "$FRESH" != "fresh" ]; then
  echo "Usage: ./start.sh [fresh]"
  exit 2
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Open Docker Desktop, wait until it says it is running, and try again."
  exit 1
fi
if [ ! -f .env ]; then
  echo "There is no .env file yet. Run:  cp .env.example .env"
  echo "Then fill in the three lines marked REQUIRED."
  exit 1
fi

# Reads one setting from .env without running the file.
setting() {
  grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r'
}
missing=""
for name in KEYCLOAK_ADMIN_PASSWORD RE_HOST_NAME RE_TEST_PASSWORD; do
  [ -n "$(setting "$name")" ] || missing="$missing $name"
done
if [ -n "$missing" ]; then
  echo "These lines in .env are empty or missing:$missing"
  echo "See .env.example for what each one is."
  exit 1
fi
ADDRESS="$(setting RE_HOST_NAME)"

# Keycloak loads its setup only into an empty database, and that setup holds the
# address and the test password. So a new address means starting from empty.
LAST=""
[ -f .re-address ] && LAST="$(cat .re-address)"
[ -f .re-mode ] && LAST="${LAST:-changed}" && rm -f .re-mode   # left by an older start.sh
if [ -z "$FRESH" ] && [ -n "$LAST" ] && [ "$LAST" != "$ADDRESS" ]; then
  echo "The address in .env is now $ADDRESS. It was set up differently last time."
  echo "Using the new address clears the pages, the proposals and Keycloak's data."
  echo "The certificate is kept."
  read -r -p "Clear and continue? (y/N) " answer
  if [ "$answer" != "y" ] && [ "$answer" != "Y" ]; then
    echo "Nothing changed."
    exit 0
  fi
  FRESH="fresh"
fi

if [ "$FRESH" = "fresh" ]; then
  echo "Clearing the old data..."
  docker compose down -v --remove-orphans
else
  # Stop anything left running from before, so a half-started setup can't linger.
  docker compose down --remove-orphans >/dev/null 2>&1 || true
fi

echo "$ADDRESS" > .re-address
echo "Starting at https://$ADDRESS. Wait for \"ResidentExpert is ready.\""
exec docker compose up --build --remove-orphans
