"""Check bids.json before it is published. Standard library only.

Usage: python3 scripts/validate.py [previous-bids.json]
With a previous file, also checks that no earlier entry was dropped or rewritten.
"""
import json
import re
import sys

SECTIONS = {
    "pavement-software", "pavement-surveys", "planning", "asset-software",
    "signs-row", "water-sewer", "parks", "work-management", "vehicle-location",
}
STATUSES = {"open", "closed", "awarded", "cancelled"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
errors = []


def err(msg):
    errors.append(msg)


def text(value, limit):
    return isinstance(value, str) and value.strip() and len(value) <= limit


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


try:
    data = load("bids.json")
    sources = load("sources.json")
except Exception as exc:  # noqa: BLE001
    print(f"A data file does not parse: {exc}")
    sys.exit(1)

source_names = {s.get("name") for s in sources.get("sources", []) if isinstance(s, dict)}
states = set(sources.get("states", []))
if not source_names:
    err("sources.json: no sources listed")

updated = data.get("updated") if isinstance(data, dict) else None
if not (isinstance(updated, str) and DATE.match(updated)):
    err("updated must be a YYYY-MM-DD date")
    updated = "9999-12-31"

run = data.get("run") if isinstance(data, dict) else None
if not isinstance(run, dict):
    err("run is missing")
    run = {}
read, failed = run.get("sourcesRead"), run.get("sourcesFailed")
if not (isinstance(read, int) and read >= 0):
    err("run.sourcesRead must be a whole number")
    read = 0
if not (isinstance(failed, list) and all(isinstance(s, str) for s in failed)):
    err("run.sourcesFailed must be a list of source names")
    failed = []
for name in failed:
    if name not in source_names:
        err(f"run.sourcesFailed names an unknown source: {name!r}")
placeholder = isinstance(data, dict) and data.get("placeholder") is True and not data.get("bids")
if placeholder:
    pass
elif source_names and read + len(failed) != len(source_names):
    err(f"every source must be accounted for: {read} read + {len(failed)} not reached != {len(source_names)} listed")
if source_names and read == 0 and not placeholder:
    err("no source was read, so this run must not be published")

bids = data.get("bids") if isinstance(data, dict) else None
if not isinstance(bids, list):
    err('bids.json must be an object with a "bids" list')
    bids = []

ids, keys = set(), set()
for j, b in enumerate(bids):
    if not isinstance(b, dict):
        err(f"bid {j}: not an object")
        continue
    w = f"bid {b.get('id', j)!r}"
    bid_id = b.get("id")
    if not (isinstance(bid_id, str) and ID.match(bid_id)):
        err(f"{w}: id must be kebab-case")
    elif bid_id in ids:
        err(f"{w}: id appears more than once")
    ids.add(bid_id)
    if b.get("section") not in SECTIONS:
        err(f"{w}: unknown section {b.get('section')!r}")
    if states and b.get("state") not in states:
        err(f"{w}: state {b.get('state')!r} is not in sources.json")
    for field, limit in (("agency", 120), ("title", 200), ("wants", 320), ("quote", 400)):
        if not text(b.get(field), limit):
            err(f"{w}: {field} is missing or too long")
    url = b.get("url")
    if not (isinstance(url, str) and url.startswith("https://")):
        err(f"{w}: url must be an https link to the official posting")
    key = (str(b.get("agency", "")).lower(), str(b.get("title", "")).lower())
    if key in keys:
        err(f"{w}: same agency and title as another entry")
    keys.add(key)
    due = b.get("due")
    if due is not None and not (isinstance(due, str) and DATE.match(due)):
        err(f"{w}: due must be a YYYY-MM-DD date or left out")
    if due is None and not text(b.get("dueNote"), 80):
        err(f"{w}: with no due date, dueNote must say why (for example 'Due date not stated')")
    for field in ("firstSeen", "lastChecked"):
        value = b.get(field)
        if not (isinstance(value, str) and DATE.match(value)):
            err(f"{w}: {field} must be a YYYY-MM-DD date")
        elif value > updated:
            err(f"{w}: {field} is later than the file's updated date")
    if b.get("changed") is not None and not DATE.match(str(b["changed"])):
        err(f"{w}: bad changed date")
    if b.get("status", "open") not in STATUSES:
        err(f"{w}: unknown status {b.get('status')!r}")
    for value in b.values():
        if isinstance(value, str) and re.search(r"<[a-zA-Z/!]", value):
            err(f"{w}: fields must be plain text, no HTML")

if len(sys.argv) > 1:
    try:
        before = load(sys.argv[1]).get("bids", [])
    except Exception as exc:  # noqa: BLE001
        err(f"previous file does not parse: {exc}")
        before = []
    now = {b.get("id"): b for b in bids if isinstance(b, dict)}
    for old in before:
        if not isinstance(old, dict):
            continue
        new = now.get(old.get("id"))
        if new is None:
            if old.get("status", "open") == "open":
                err(f"bid {old.get('id')!r}: an open entry was removed; mark it closed instead")
            continue
        for field in ("firstSeen", "url", "agency"):
            if new.get(field) != old.get(field):
                err(f"bid {old.get('id')!r}: {field} must not change once listed")

if errors:
    print("The data check failed:")
    for e in errors:
        print(" -", e)
    sys.exit(1)
open_count = sum(1 for b in bids if isinstance(b, dict) and b.get("status", "open") == "open")
print(f"bids.json OK: {len(bids)} entries, {open_count} open; {read} sources read, {len(failed)} not reached")
