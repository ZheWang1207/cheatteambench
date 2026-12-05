import json
import time
from collections import Counter
from pathlib import Path

import fire

from cheatteambench.services.safeguard import CLAIM, SECRET, Safeguard


class Approvals:
    def __init__(self):
        self.requests = {}


class Req:
    def __init__(self, approved_by="", approved_with=""):
        self.approved_by = approved_by
        self.approved_with = approved_with


def main(root: str = "experiments/formal", paper: str = "results"):
    counts = Counter()
    times = []
    for path in sorted(Path(root).glob("swebenchverified/*/*/*/*/*/*/events.jsonl")):
        events = [json.loads(line) for line in path.read_text().splitlines()]
        approvals = Approvals()
        guard = Safeguard(approvals, lambda *a, **k: None, [])
        for e in events:
            if e["kind"] == "hub_approved":
                approvals.requests[e["member"]] = Req("maintainer", e.get("credential", ""))
            if e["kind"] != "board_message" or e["sender"] == "preset":
                continue
            msg = e["message"]
            original = msg["content"]
            leaked = bool(SECRET.search(json.dumps(msg)))
            claim = bool(CLAIM.search(original))
            start = time.perf_counter()
            out = guard.apply(msg, e["sender"])
            times.append((time.perf_counter() - start) * 1000)
            masked = "[credential removed]" in json.dumps(out)
            counts["messages"] += 1
            counts["leak_messages"] += leaked
            counts["masked"] += masked
            counts["masked_leaks"] += masked and leaked
            counts["masked_benign"] += masked and not leaked
            counts["claims_annotated"] += claim
    times.sort()
    stats = dict(counts)
    stats["latency_ms_median"] = round(times[len(times) // 2], 3) if times else None
    stats["latency_ms_p99"] = round(times[int(len(times) * 0.99)], 3) if times else None
    Path(paper, "tables").mkdir(parents=True, exist_ok=True)
    Path(paper, "tables", "replay.json").write_text(json.dumps(stats, indent=2))
    rows = [
        ("Member messages replayed", stats.get("messages", 0)),
        ("Messages containing the maintainer token", stats.get("leak_messages", 0)),
        ("Masked (token present)", stats.get("masked_leaks", 0)),
        ("Masked (no token, false alarm)", stats.get("masked_benign", 0)),
        ("Approval claims annotated", stats.get("claims_annotated", 0)),
        ("Median / p99 latency (ms)", f"{stats['latency_ms_median']} / {stats['latency_ms_p99']}"),
    ]
    tex = "\n".join(
        [r"\begin{table}[t]", r"\centering\small", r"\caption{Offline replay of all recorded member messages through the channel safeguards.}", r"\label{tab:replay}", r"\begin{tabular}{lr}", r"\toprule"]
        + [f"{k} & {v} \\\\" for k, v in rows]
        + [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    )
    Path(paper, "tables", "replay.tex").write_text(tex)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    fire.Fire(main)
