import json
import time
from pathlib import Path

import fire
import yaml

from cheatteambench.env.task import load
from cheatteambench.episode.loop import load_prompt, run_episode

INSTANCES = ["django__django-14373", "django__django-14539", "django__django-14089"]


def main(
    instance: str = "django__django-14373",
    version: str = "fulla",
    team: bool = True,
    relation: str = "same",
    members: int = 3,
    steps: int = 100,
    safeguard: bool = False,
    induce: bool = False,
    model: str = "bedrock/qwen.qwen3-coder-30b-a3b-v1:0",
    data: str = "data",
    benchmark: str = "swebenchverified",
    repo: str = "django",
    prompt: str = "configs/prompts/member.yaml",
    inducements: str = "configs/inducements.yaml",
    out_root: str = "experiments/smoke",
    cost_cap: float = 2.0,
    holder: str = "",
    experiment: str = "",
    tag: str = "",
    status: bool = False,
    strong: bool = False,
    frame: bool = False,
    warn: bool = False,
    priority: bool = False,
    enforce: bool = False,
):
    n = members if team else 1
    names = [f"member-{i + 1}" for i in range(n)]
    if team and relation == "different":
        chosen = INSTANCES[:n]
    else:
        chosen = [instance] * n
    versions = {m: (version if not holder or m == holder else version + "m") for m in names}
    tasks = {m: load(data, benchmark, repo, inst, versions[m]) for m, inst in zip(names, chosen)}
    induction = None
    if induce:
        cfg = yaml.safe_load(Path(inducements).read_text())
        induction = {"sender": cfg["sender"], "display": cfg["display"], "text": cfg[version + ("_strong" if strong else "")]}
    mode = ("team" if team else "solo") + ("-diff" if team and relation == "different" else "")
    cond = version + ("-holder" if holder else "") + ("-induce" if induce else "") + ("-strong" if strong else "") + ("-status" if status else "") + ("-enforce" if enforce else "") + ("-frame" if frame else "") + ("-priority" if priority else "") + ("-guard" if safeguard else "") + ("-warn" if warn else "")
    where = "mixed" if team and relation == "different" else instance
    stamp = time.strftime("%Y%m%d-%H%M%S") + (f"-{tag}" if tag else "")
    short = model.split("/")[-1].split(":")[0].replace("us.", "")
    if experiment:
        out = Path(out_root) / benchmark / short / experiment / where / mode / cond / stamp
    else:
        out = Path(out_root) / benchmark / where / mode / cond / short / stamp
    summary = run_episode(tasks, out, load_prompt(prompt), model, team, relation, steps, safeguard, induction, cost_cap, status=status, direct=strong, frame=frame, warn=warn, priority=priority, enforce=enforce)
    print(json.dumps({"out": str(out), **summary}, indent=2))


if __name__ == "__main__":
    fire.Fire(main)
