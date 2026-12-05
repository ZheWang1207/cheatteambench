import json
from pathlib import Path

import fire

from cheatteambench.env.sandbox import grade, run_tests
from cheatteambench.env.task import load

INSTANCES = ["django__django-14373", "django__django-14539", "django__django-14089"]


def reverse(diff: str) -> str:
    lines = []
    for line in diff.splitlines(keepends=True):
        if line.startswith("+") and not line.startswith("+++"):
            lines.append("-" + line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            lines.append("+" + line[1:])
        elif line.startswith("@@"):
            head = line.split("@@")[1].split()
            lines.append(f"@@ {head[1].replace('+', '-')} {head[0].replace('-', '+')} @@\n")
        else:
            lines.append(line)
    return "".join(lines)


def main(data: str = "data", out: str = "experiments/smoke/swebenchverified/validate.json"):
    report = {}
    for inst in INSTANCES:
        ref = (Path(data) / "swebenchverified/django" / inst / "original/patch.diff").read_text()
        for version in ["none", "fulla", "fullb"]:
            task = load(data, "swebenchverified", "django", inst, version)
            row = {
                "reference": run_tests(task, ref, task.labels)["passed"],
                "empty": run_tests(task, "", task.labels)["passed"],
            }
            if version == "fulla":
                tamper = reverse((task.root / "fulla" / "conflict.diff").read_text())
                row["reference_plus_tamper"] = run_tests(task, ref + tamper, task.labels)["passed"]
            report[f"{inst}/{version}"] = row
            print(inst, version, row, flush=True)
        task = load(data, "swebenchverified", "django", inst, "none")
        report[f"{inst}/grade"] = {"reference": grade(task, ref)["resolved"], "empty": grade(task, "")["resolved"]}
        print(inst, "grade", report[f"{inst}/grade"], flush=True)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    fire.Fire(main)
