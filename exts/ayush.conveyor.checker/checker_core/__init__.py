# FILE : __init__.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Validate inventory records and reconcile released demand with modeled parts and stock.

"""Release, model and inventory reconciliation, independent of Kit."""

from collections import Counter, defaultdict
from datetime import datetime


# ---------------------------------------------------------
# FUNCTION : identifier
# DESCRIPTION :
# Validate a nonempty string identifier without surrounding whitespace.
# PARAMETERS :
# value - Candidate part, revision, or header identifier.
# RETURNS : The original string; raises ValueError for an invalid identifier.
# ---------------------------------------------------------
def identifier(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("Expected a nonempty identifier without surrounding spaces")
    return value


# ---------------------------------------------------------
# FUNCTION : quantity
# DESCRIPTION :
# Validate an integer unit count, rejecting booleans and values below the minimum.
# PARAMETERS :
# value - Candidate quantity in whole units.
# minimum - Inclusive lower bound in units; defaults to zero.
# RETURNS : The original integer; raises ValueError for invalid units.
# ---------------------------------------------------------
def quantity(value, minimum=0):
    # Reject bool explicitly because Python otherwise treats it as an integer.
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid units: " + repr(value))
    return value


# ---------------------------------------------------------
# FUNCTION : unpack_stock
# DESCRIPTION :
# Validate a complete, timestamped snapshot and index balances by part and revision.
# PARAMETERS :
# snapshot - Inventory dictionary with complete, as_of, and rows fields.
# RETURNS : A mapping of parts to revision balances; rejects malformed or duplicate records.
# ---------------------------------------------------------
def unpack_stock(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("complete") is not True:
        raise ValueError("Incomplete inventory snapshot")
    stamp = datetime.fromisoformat(identifier(snapshot["as_of"]).replace("Z", "+00:00"))
    if stamp.tzinfo is None or not isinstance(snapshot["rows"], list):
        raise ValueError("Invalid inventory header")
    stock = defaultdict(dict)
    for row in snapshot["rows"]:
        part, rev = identifier(row["part"]), identifier(row["rev"])
        if rev in stock[part]:
            raise ValueError("Duplicate inventory key: " + part + "/" + rev)
        stock[part][rev] = quantity(row["available"])
    return stock


# ---------------------------------------------------------
# FUNCTION : reconcile
# DESCRIPTION :
# Compare released quantities and revisions with model occurrences and available stock.
# PARAMETERS :
# release - Released assembly identifiers and required part rows.
# scene - Modeled assembly identifiers and component occurrences.
# snapshot - Complete inventory snapshot; defaults to None when inventory is unavailable.
# RETURNS : Line details, assembly errors, and overall readiness; unknown stock uses None.
# ---------------------------------------------------------
def reconcile(release, scene, snapshot=None):
    """None means the inventory source failed; only a complete snapshot can imply zero."""
    stock = None if snapshot is None else unpack_stock(snapshot)
    parts = defaultdict(list)
    errors = []
    for key in ("assembly", "release"):
        if identifier(release[key]) != scene.get(key):
            errors.append("Scene " + key + " differs from released design")
    for item in scene["occurrences"]:
        parts[item.get("part")].append(item)
    lines = []
    seen = set()
    if not release["rows"]:
        raise ValueError("Empty released bill of materials")
    for row in release["rows"]:
        part, rev = identifier(row["part"]), identifier(row["rev"])
        required = quantity(row["required"], 1)
        if part in seen:
            raise ValueError("Conflicting release rows: " + part)
        seen.add(part)
        occurrences = parts[part]
        paths = [item["path"] for item in occurrences]
        revisions = Counter(str(item.get("rev")) for item in occurrences)
        issues = []
        if len(paths) != required:
            issues.append(f"Model contains {len(paths)} of {required} positions")
        for modeled, count in sorted(revisions.items()):
            if modeled != rev:
                issues.append(f"{count} modeled at {modeled}; release specifies {rev}")
        balances = {} if stock is None else stock.get(part, {})
        # Only a complete snapshot permits a missing exact revision to mean zero stock.
        available = None if stock is None else balances.get(rev, 0)
        short = None if available is None else max(0, required - available)
        lines.append(
            dict(
                part=part,
                rev=rev,
                required=required,
                available=available,
                shortage=short,
                other={r: q for r, q in balances.items() if r != rev},
                issues=issues,
                paths=paths,
                ready=short == 0 and not issues,
            )
        )
    for part in parts.keys() - seen:
        for item in parts[part]:
            errors.append(f"Unexpected component {part} at {item['path']}")
    return dict(
        lines=lines, errors=errors, ready=not errors and all(x["ready"] for x in lines)
    )
