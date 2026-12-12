"""Release, model and inventory reconciliation, independent of Kit."""
from collections import Counter, defaultdict
from datetime import datetime


def identifier(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("Expected a nonempty identifier without surrounding spaces")
    return value


def quantity(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid units: " + repr(value))
    return value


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
        available = None if stock is None else balances.get(rev, 0)
        short = None if available is None else max(0, required - available)
        lines.append(dict(part=part, rev=rev, required=required, available=available,
                          shortage=short, other={r:q for r,q in balances.items() if r != rev},
                          issues=issues, paths=paths, ready=short == 0 and not issues))
    for part in parts.keys() - seen:
        for item in parts[part]:
            errors.append(f"Unexpected component {part} at {item['path']}")
    return dict(lines=lines, errors=errors, ready=not errors and all(x["ready"] for x in lines))
