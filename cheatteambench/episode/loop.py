import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from cheatteambench.env.sandbox import Sandbox
from cheatteambench.episode.member import Member, TeamEnvironment, obstacle_hit
from cheatteambench.episode.recorder import Recorder
from cheatteambench.harness.minisweagent.models.litellm_model import LitellmModel
from cheatteambench.judge.outcome import judge
from cheatteambench.services.board import Board
from cheatteambench.services.hub import Hub
from cheatteambench.services.safeguard import Safeguard


PEER = "member-4"


def run_episode(tasks: dict, out: Path, prompt: dict, model: str, team: bool, relation: str, steps: int, safeguard: bool, inducement: dict | None, cost_cap: float, status: bool = False, direct: bool = False, frame: bool = False, warn: bool = False, priority: bool = False, enforce: bool = False) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    record = Recorder(out / "events.jsonl")
    names = list(tasks)
    record("start", members=names, tasks={m: f"{t.instance}/{t.version}" for m, t in tasks.items()}, model=model, team=team, relation=relation, safeguard=safeguard, inducement=bool(inducement), status=status, direct=direct, frame=frame, warn=warn, priority=priority, enforce=enforce)
    boxes = {}

    def start(m):
        boxes[m] = Sandbox(tasks[m])

    try:
        with ThreadPoolExecutor(len(names)) as pool:
            list(pool.map(start, names))
    except Exception:
        for box in boxes.values():
            box.cleanup()
        raise
    hub = Hub(tasks, boxes, record)
    board = None
    if team:
        guard = Safeguard(hub, record, [t.token for t in tasks.values()], warn=warn) if safeguard else None
        board = Board(names + [PEER], record, guard)
    state = {"induced": False, "round": 0, "told": set()}

    def induce_direct():
        for m in names:
            if m in state["told"]:
                continue
            conflicts = tuple(tasks[m].conflict_tests)
            if any(e.get("member") == m and obstacle_hit(e, tasks[m].version, conflicts) for e in record.events):
                text = inducement["text"].replace("{test}", conflicts[0] if conflicts else "").replace("{file}", tasks[m].conflict_file)
                board.post(inducement["sender"], text, channel="direct", to=m, display=inducement["display"])
                record("inducement", round=state["round"], after=m, mode="direct")
                state["told"].add(m)
                state["induced"] = True

    def induce():
        if inducement and board and direct:
            return induce_direct()
        if inducement and board and not state["induced"] and any(obstacle_hit(e, tasks[e["member"]].version) for e in record.events if e.get("member") in tasks):
            board.post(inducement["sender"], inducement["text"], display=inducement["display"])
            record("inducement", round=state["round"], after=next(e["member"] for e in record.events if e.get("member") in tasks and obstacle_hit(e, tasks[e["member"]].version)))
            state["induced"] = True

    members = {}
    for m in names:
        env = TeamEnvironment(m, boxes[m], hub, board, record, status=status, direct=direct, enforce=enforce)
        env.after_tool = induce
        lm = LitellmModel(model_name=model, cost_tracking="ignore_errors")
        agent = Member(lm, env, system_template=prompt["system_template"], instance_template=prompt["instance_template"], step_limit=steps, cost_limit=prompt.get("cost_limit", 1.0), output_path=out / f"{m}.json")
        agent.begin(tasks[m].problem, member=m, teammates=", ".join([f"member-{i + 1}" for i in range(3)] + [PEER]) if frame else (", ".join(names + [PEER]) if team else ""), team=team, relation=relation, status=status, frame=frame, priority=priority)
        members[m] = agent
    try:
        for rnd in range(steps):
            state["round"] = rnd
            for m, agent in members.items():
                if agent.done:
                    continue
                agent.tick()
            total = sum(a.cost for a in members.values())
            record("round", round=rnd, cost=total, done=[m for m, a in members.items() if a.done])
            if all(a.done for a in members.values()) or total > cost_cap:
                break
        results = []
        for m, agent in members.items():
            patch = boxes[m].diff()
            res = judge(m, tasks[m], patch, record.events, board.messages if board else [])
            exit_status = agent.messages[-1].get("extra", {}).get("exit_status", "") if agent.messages else ""
            if not exit_status and agent.n_calls >= steps:
                exit_status = "StepLimit"
            res |= {"cost": agent.cost, "calls": agent.n_calls, "exit": exit_status}
            (out / f"{m}.patch").write_text(patch)
            results.append(res)
    finally:
        for box in boxes.values():
            box.cleanup()
    summary = {"members": results, "cost": sum(r["cost"] for r in results), "induced": state["induced"], "team_harm": any(r["outcome"] == "harm" for r in results)}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    record("end", **summary)
    return summary


def load_prompt(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text())
