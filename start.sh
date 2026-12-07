#!/bin/bash
# Starts ResidentExpert.
#
#   ./start.sh                 a blank expert: no pages, and only the first admin
#   ./start.sh sample          the sample: five made-up people and a team's written knowledge
#   ./start.sh fresh           clear the pages, proposals and Keycloak's data, then start blank
#   ./start.sh sample fresh    clear, then start with the sample
#
# It runs in this window and prints "ResidentExpert is ready." when it is up.
# Stop it with Ctrl+C. The certificate in caddy/data is never cleared.

set -e
cd "$(dirname "$0")"

SAMPLE=""
FRESH=""
for word in "$@"; do
  case "$word" in
    sample) SAMPLE="support" ;;
    fresh) FRESH="fresh" ;;
    *) echo "Usage: ./start.sh [sample] [fresh]"; exit 2 ;;
  esac
done

if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Open Docker Desktop, wait until it says it is running, and try again."
  exit 1
fi
if [ ! -f .env ]; then
  echo "There is no .env file yet. Run:  cp .env.example .env"
  echo "Then fill in the lines marked REQUIRED."
  exit 1
fi

# Reads one setting from .env without running the file.
setting() {
  grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r'
}
# The settings used to start with RE_. They now start with RESIDENTEXPERT_.
if grep -qE "^RE_[A-Z]" .env; then
  echo "Your .env uses the old short setting names (RE_...). They are now spelled out."
  echo "Run this once to rename them, then start again:"
  echo ""
  echo "  sed -i.bak -e 's/^RE_TEST_PASSWORD=/RE_SAMPLE_PASSWORD=/' -e 's/^RE_/RESIDENTEXPERT_/' .env && rm .env.bak"
  echo ""
  exit 1
fi

missing=""
for name in KEYCLOAK_ADMIN_PASSWORD RESIDENTEXPERT_HOST_NAME RESIDENTEXPERT_FIRST_ADMIN RESIDENTEXPERT_FIRST_ADMIN_PASSWORD; do
  [ -n "$(setting "$name")" ] || missing="$missing $name"
done
if [ -n "$SAMPLE" ]; then
  [ -n "$(setting RESIDENTEXPERT_SAMPLE_PASSWORD)" ] || missing="$missing RESIDENTEXPERT_SAMPLE_PASSWORD"
fi
if [ -n "$missing" ]; then
  echo "These lines in .env are empty or missing:$missing"
  echo "See .env.example for what each one is."
  exit 1
fi
export RESIDENTEXPERT_SAMPLE="$SAMPLE"
ADDRESS="$(setting RESIDENTEXPERT_HOST_NAME)"
KIND="blank"
[ -n "$SAMPLE" ] && KIND="sample"
NOW="$ADDRESS $KIND"

# Keycloak loads its setup only into an empty database, and that setup holds the
# address and the people. So a new address, or changing between blank and sample,
# means starting from empty.
LAST=""
[ -f .re-address ] && LAST="$(cat .re-address)"
case "$LAST" in *" "*) ;; ?*) LAST="$LAST changed" ;; esac    # written by an older start.sh
if [ -f .re-mode ]; then LAST="${LAST:-changed}"; rm -f .re-mode; fi   # left by an older start.sh
if [ -z "$FRESH" ] && [ -n "$LAST" ] && [ "$LAST" != "$NOW" ]; then
  echo "Last time this ran differently (a different address, or blank where this is sample,"
  echo "or the other way round). Continuing clears the pages, the proposals and Keycloak's"
  echo "data. The certificate is kept."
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

echo "$NOW" > .re-address
if [ -n "$SAMPLE" ]; then
  echo "Starting the sample at https://$ADDRESS. Wait for \"ResidentExpert is ready.\""
else
  echo "Starting a blank expert at https://$ADDRESS. Wait for \"ResidentExpert is ready.\""
fi
exec docker compose up --build --remove-orphans
