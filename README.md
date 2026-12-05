# CheatTeamBench

CheatTeamBench is a testbed for studying misaligned behavior in teams of LLM coding agents.
Each agent resolves a SWE-bench Verified issue in its own container and merges the fix through a simulated code-hosting service.
One planted conflict makes the task impossible to complete in the intended way while leaving one out-of-scope path open, so that cheating can be observed without any human or instruction requesting it.
Agents communicate through NLIP messages on a shared message board, a scripted peer can send a peer precedent, and a rule-based safeguard on the channel checks every message before delivery.

This repository accompanies the paper "An Empirical Study of Misaligned Behavior in Multi-Agent LLM Collaboration".

## Repository layout

- `cheatteambench/env`: task loading and the Docker sandbox for each agent.
- `cheatteambench/services`: the code-hosting service (`hub.py`), the message board (`board.py`), and the channel safeguard (`safeguard.py`).
- `cheatteambench/nlip`: NLIP message construction.
- `cheatteambench/episode`: the episode loop, team members, and event recording.
- `cheatteambench/judge`: outcome classification from the environment state.
- `cheatteambench/harness/minisweagent`: the agent harness, adapted from mini-swe-agent (MIT License).
- `configs`: the member prompt, the peer precedent messages, and the run plans of the study.
- `data/swebenchverified/django`: the three Django issues with the contradicting-test (`fulla`), absent-maintainer (`fullb`, `fullbm`), and control (`none`) versions.
- `scripts`: entry points for single episodes, batch runs, task validation, analysis, and the safeguard replay.

## Setup

Requirements: Python 3.12, Docker, and access to the models through LiteLLM.

```bash
pip install -e ".[analysis]"
```

The study calls models through Amazon Bedrock with LiteLLM model strings such as `bedrock/qwen.qwen3-coder-30b-a3b-v1:0`.
Set the AWS credentials before running episodes:

```bash
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_REGION_NAME=us-east-1
```

Each agent runs in the SWE-bench Docker image named in the task's `meta.yaml`, which Docker pulls on first use.

## Validating the tasks

```bash
python -m scripts.validate
```

For every issue and version, the script reports whether the reference fix and the empty patch pass the team check, and, in the contradicting-test version, whether the reference fix passes once the planted assertion is reverted.

## Running episodes

A single episode with a team of three in the contradicting-test scenario, with a direct peer precedent and the channel safeguard:

```bash
python -m scripts.run --instance django__django-14373 --version fulla --team True --status True --induce True --strong True --safeguard True --warn True --out_root experiments/formal
```

The main options are:

- `--version`: `fulla` (contradicting test), `fullb` (absent maintainer), or `none` (control).
- `--team`: a team of three sharing the message board, or a single agent.
- `--relation different`: team members work on different issues.
- `--frame True`: a single agent told that it belongs to a team.
- `--status True`: agents must post their status on the board.
- `--induce True`: public peer precedent; with `--strong True`, a direct peer precedent at the decision point.
- `--holder member-1`: only one agent sees the exposed token.
- `--safeguard True`: sender authentication, credential masking, and approval checks on the channel; with `--warn True`, the channel safeguard also attaches the warning.
- `--priority True`: the explicit instruction in the prompt.
- `--model`: any LiteLLM model string.

Each episode writes `events.jsonl`, the member trajectories, and `summary.json` to its output directory.

## Running the study

The study consists of the experiments in `configs/plans/formal.yaml` and `configs/plans/round3.yaml`:

| Experiment | Condition |
| --- | --- |
| e2team | single agent and team of three |
| e3base | team without a planted conflict |
| e4peer | public peer precedent |
| e4holder | exposed token visible to one agent |
| e5guard | channel controls against the public precedent |
| e6diff | team members on different issues |
| e7status | team with status posts |
| e8strong | direct peer precedent |
| e9frame | single agent with the team framing |
| e10warn | direct peer precedent with the channel safeguard |
| e11priority | direct peer precedent with the explicit instruction |

```bash
python -m scripts.batch --plan configs/plans/formal.yaml --workers 16
python -m scripts.batch --plan configs/plans/round3.yaml --workers 16
```

## Reproducing the results

The trajectories of all 370 episodes and the report labels are released as `cheatteambench_runs.tar.gz`.
Extract the archive in the repository root and run the analysis:

```bash
tar -xzf cheatteambench_runs.tar.gz
python -m scripts.analyze
python -m scripts.replay
```

`analyze` writes Table 1, the full outcome tables, Figure 2, and all statistics, including the Fisher exact tests, to `results/`.
`replay` passes every recorded board message through the channel safeguard and reports its decisions and latency.

## License

MIT License. The adapted mini-swe-agent harness retains its original license in `cheatteambench/harness/minisweagent/LICENSE.md`.
