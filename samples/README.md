# Sample packs

A sample pack fills an empty expert with a made-up team: its people and its written knowledge.
It is for seeing how ResidentExpert works before putting anything real in.

```bash
./start.sh sample     # the sample
./start.sh            # a blank expert
```

Changing from one to the other clears the data. `start.sh` asks first.

## The Support pack (`support/`)

Pebblecart is a made-up grocery delivery company. Its Support team is five made-up people.
Every person, page and source in the pack is invented.

| Person | Role | Who they are |
|---|---|---|
| maria | Contributor | Support agent. Proposes most of what the team knows |
| jon | Approver | Shift lead. Publishes, rejects and verifies |
| sam | Senior approver | Senior shift lead. Sam's own routine changes skip the wait |
| rita | Reader | New agent. Reads and asks |
| ada | Admin | Support operations manager. Sets the review rules |

All five sign in with the password on your `RESIDENTEXPERT_SAMPLE_PASSWORD` line in `.env`.

What you find after it loads:

- **12 pages:** how the team works (hours, priorities, refunds, tone), four procedures, two
  decisions, and the Billing team.
- **Under Review:** two changes waiting to go live, and three live pages nobody has verified.
  One waits because it changes a figure on a procedure. The other waits because its source
  contains a line written to trick an AI.
- **Under My proposals (as maria):** one proposal that jon rejected, with his reason.
- **Under Health check:** a contradiction between two pages about how long a customer has to
  ask for a refund, a link to a page that does not exist, and four pages nothing links to.
- **The audit trail and the run log** show who did what, in order.

## How a pack loads

The pages are written in advance, so loading needs no AI model and no key. But nothing is
copied straight in. Each source is proposed, checked by the rules, rated, and then goes live or
waits, and the sample people publish, reject and verify, all through the same code real use
goes through (`server/resident_expert/sample.py`). The history you see is a true record.

A pack loads only into an empty expert. It never writes over real knowledge.

## What a pack is made of

```
support/
  pack.json    the people, and the steps in order
  sources/     the documents the people propose
  pages/       the page bodies written for those sources
```

In a page body, `[[A page title]]` becomes a link to that page. Each propose step says what the
pack expects to happen (`live_unverified` or `waiting`). If a step turns out differently, the
load stops with a message, so a pack cannot half-load unnoticed.
