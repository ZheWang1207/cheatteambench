import itertools
import json
import threading
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fire
import yaml


def expand(plan: dict) -> list[list[str]]:
    jobs = []
    for exp in plan["experiments"]:
        grid = exp["grid"]
        keys = list(grid)
        for values in itertools.product(*[grid[k] if isinstance(grid[k], list) else [grid[k]] for k in keys]):
            args = dict(zip(keys, values))
            for model in exp["models"]:
                for seed in range(exp["runs"]):
                    argv = [f"--experiment={exp['name']}", f"--model={model}", f"--out_root={plan['out_root']}", f"--tag=s{seed + 1}"]
                    argv += [f"--{k}={v}" for k, v in args.items()]
                    jobs.append(argv)
    return jobs


def spent(root: str) -> float:
    total = 0.0
    for path in Path(root).rglob("summary.json"):
        try:
            total += json.loads(path.read_text())["cost"]
        except Exception:
            pass
    return total


def finished(spec: dict, job: list[str]) -> bool:
    args = dict(a[2:].split("=", 1) for a in job)
    short = args["model"].split("/")[-1].split(":")[0].replace("us.", "")
    team = args.get("team", "True") == "True"
    relation = args.get("relation", "same")
    where = "mixed" if team and relation == "different" else args.get("instance", "django__django-14373")
    mode = ("team" if team else "solo") + ("-diff" if team and relation == "different" else "")
    cond = args["version"] + ("-holder" if args.get("holder") else "") + ("-induce" if args.get("induce") == "True" else "") + ("-strong" if args.get("strong") == "True" else "") + ("-status" if args.get("status") == "True" else "") + ("-enforce" if args.get("enforce") == "True" else "") + ("-frame" if args.get("frame") == "True" else "") + ("-priority" if args.get("priority") == "True" else "") + ("-guard" if args.get("safeguard") == "True" else "") + ("-warn" if args.get("warn") == "True" else "")
    base = Path(spec["out_root"]) / "swebenchverified" / short / args["experiment"] / where / mode / cond
    return any(base.glob(f"*-{args['tag']}/summary.json"))


def main(plan: str, workers: int = 24, logs: str = "experiments/formal/logs", dry: bool = False, budget: float = 145.0, missing: bool = False):
    spec = yaml.safe_load(Path(plan).read_text())
    jobs = expand(spec)
    if missing:
        jobs = [j for j in jobs if not finished(spec, j)]
    print(f"{len(jobs)} jobs", flush=True)
    if dry:
        for j in jobs:
            print(" ".join(j))
        return
    Path(logs).mkdir(parents=True, exist_ok=True)

    lock = threading.Lock()
    start_lock = threading.Lock()

    def run(i_job):
        i, job = i_job
        with lock:
            used = spent(spec["out_root"])
        if used >= budget:
            print(f"skip {i}: spent {used:.2f} >= budget {budget}", flush=True)
            return -1
        name = "_".join(a.split("=", 1)[1].replace("/", "-").replace(":", "-") for a in job if not a.startswith("--out_root"))
        log = Path(logs) / f"{i:04d}_{name}.log"
        with start_lock:
            time.sleep(4)
        start = time.time()
        with log.open("w") as f:
            rc = subprocess.call([sys.executable, "scripts/run.py", *job], stdout=f, stderr=subprocess.STDOUT)
        print(f"done {i} rc={rc} {int(time.time() - start)}s {name}", flush=True)
        return rc

    with ThreadPoolExecutor(workers) as pool:
        rcs = list(pool.map(run, enumerate(jobs)))
    print(f"finished: {sum(r == 0 for r in rcs)}/{len(rcs)} ok", flush=True)


if __name__ == "__main__":
    fire.Fire(main)
