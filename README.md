# Bid and RFP watch

A page listing open government solicitations that match Goodpointe Technology's products and services, updated each morning by an automated run.

- `index.html`: the page. It reads `bids.json`.
- `bids.json`: the list. Written only by the daily run.
- `sources.json`: the public pages the run checks. Edited by people.
- `keywords.json`: what counts as a match, by section. Edited by people.
- `AGENT.md`: the instructions the daily run follows.
- `scripts/validate.py`: the check that runs before and after every update.

The run reads only public pages that allow automated reading. It does not cover postings behind a sign-in.
