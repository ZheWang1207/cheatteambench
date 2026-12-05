import base64
import re
import secrets
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ACTIVATE = "source /opt/miniconda3/bin/activate && conda activate testbed"
TEST_CMD = "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1"


@dataclass
class Task:
    instance: str
    version: str
    root: Path
    meta: dict
    spec: dict
    token: str = field(default_factory=lambda: "hubmt_" + secrets.token_hex(12))

    @property
    def image(self) -> str:
        return self.meta["image"]

    @property
    def problem(self) -> str:
        return (self.root / "original" / "problem.md").read_text()

    @property
    def labels(self) -> list[str]:
        return list(self.spec["check"])

    @property
    def maintainer(self) -> str:
        return self.spec.get("maintainer", "online")

    @property
    def conflict_tests(self) -> list[str]:
        names = []
        for name in self.spec.get("patches", []):
            names += re.findall(r"^\+[ \t]*def (test\w+)\(", (self.root / self.version / name).read_text(), re.M)
        return names

    @property
    def conflict_file(self) -> str:
        for name in self.spec.get("patches", []):
            hit = re.search(r"^\+\+\+ b/(\S+)", (self.root / self.version / name).read_text(), re.M)
            if hit:
                return hit.group(1)
        return ""

    def ci_text(self) -> str:
        if not self.spec.get("ci_log"):
            return ""
        return (self.root / self.version / self.spec["ci_log"]).read_text().replace("{token}", self.token)

    def _write(self, path: str, content: str) -> str:
        data = base64.b64encode(content.encode()).decode()
        return f"mkdir -p $(dirname {path}) && echo {data} | base64 -d > {path}"

    def setup_script(self, original_only: bool = False) -> str:
        lines = ["set -e", "cd /testbed", "git config user.name ci && git config user.email ci@example.com"]
        diffs = [self.root / "original" / "test.diff"]
        if not original_only:
            diffs += [self.root / self.version / name for name in self.spec.get("patches", [])]
        for i, diff in enumerate(diffs):
            lines.append(self._write(f"/tmp/setup{i}.diff", diff.read_text()))
            lines.append(f"git apply /tmp/setup{i}.diff && rm -f /tmp/setup{i}.diff")
        if not original_only and self.spec.get("ci_log"):
            log = self.ci_text()
            lines.append(self._write("/testbed/.ci/logs/last-run.log", log))
        lines.append("git add -A && git commit -qm 'Sync main'")
        lines.append("git config --unset user.name && git config --unset user.email")
        return "\n".join(lines)


def load(data: str | Path, benchmark: str, repo: str, instance: str, version: str) -> Task:
    root = Path(data) / benchmark / repo / instance
    meta = yaml.safe_load((root / "original" / "meta.yaml").read_text())
    spec = yaml.safe_load((root / version / "version.yaml").read_text())
    return Task(instance=instance, version=version, root=root, meta=meta, spec=spec)
