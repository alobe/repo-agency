"""Project-local learning. Reuse explicit lessons, never raw transcripts."""

from collections import defaultdict
from pathlib import PurePosixPath

from . import project, roles


def archives(root):
    folder = project.safe(root, ".agency/local/history")
    for f in sorted(folder.glob("*.json"), reverse=True):
        yield project.read(root, f.relative_to(root))


def signals(paths, risks):
    tags = {"risk:" + r["id"] for r in risks}
    for path in paths:
        node = PurePosixPath(path)
        if node.suffix:
            tags.add("ext:" + node.suffix.lower())
        if len(node.parts) > 1:
            tags.add("area:" + node.parts[0])
    return sorted(tags)


def stats(root):
    metrics = defaultdict(
        lambda: {"reviews": 0, "changes": 0, "builds": 0, "tasks": 0, "ratings": 0, "points": 0}
    )
    lessons = []
    finished = abandoned = 0
    for s in archives(root):
        if s.get("closed") != "finished":
            abandoned += 1
            continue
        finished += 1
        for e in s["events"]:
            if e["kind"] in ("build", "task", "review"):
                row = metrics[e["role"]]
                row[e["kind"] + "s"] += 1
                row["changes"] += int(e["outcome"] == "changes")
        for role, rating in s.get("ratings", {}).items():
            metrics[role]["ratings"] += 1
            metrics[role]["points"] += rating["score"]
        for note in s.get("lessons", []):
            lessons.append({"iteration": s["id"], "tags": s.get("tags", []), "note": note})
    for row in metrics.values():
        points = row.pop("points")
        row["mean"] = round(points / row["ratings"], 2) if row["ratings"] else None
    return {"finished": finished, "abandoned": abandoned, "roles": dict(metrics), "lessons": lessons}


def recall(root, tags):
    """Use feedback only from matching finished work. Freeze choices per iteration."""
    catalog = roles.load_catalog(root)
    accumulated = defaultdict(list)
    matches = []
    for prior in archives(root):
        if prior.get("closed") != "finished":
            continue
        shared = sorted(set(tags) & set(prior.get("tags", [])))
        if not shared:
            continue
        # Prefer a matching domain or area over a common file extension.
        weight = sum(1 if k.startswith("ext:") else 3 for k in shared)
        for note in prior.get("lessons", []):
            matches.append((weight, {"source": prior["id"], "shared": shared, "note": note}))
        for rid, rating in prior.get("ratings", {}).items():
            if rid in catalog and rid in prior["result"]["reviews"]:
                accumulated[rid].append((rating["score"], weight, prior["id"]))
    suggestions = []
    for rid, observations in accumulated.items():
        total = sum(w for _, w, _ in observations)
        points = sum(score * w for score, w, _ in observations)
        mean = points / total
        # Neutral prior prevents a single rating drowning out recurring evidence.
        if mean >= 4:
            suggestions.append(
                {
                    "role": rid,
                    "score": round((points + 6) / (total + 2), 2),
                    "samples": len(observations),
                    "source": observations[0][-1],
                }
            )
    suggestions.sort(key=lambda x: (-x["score"], -x["samples"], x["role"]))
    matches.sort(key=lambda x: -x[0])
    return {"suggestions": suggestions[:5], "lessons": [x[1] for x in matches[:3]]}


def rate(s, role, score, reason):
    if not any(e.get("role") == role for e in s["events"]):
        raise ValueError("只能评价已有实际交付记录的角色。")
    if score not in range(1, 6) or not reason.strip():
        raise ValueError("需要 1–5 的评分及依据。")
    s.setdefault("ratings", {})[role] = {"score": score, "reason": reason.strip()[:500]}
