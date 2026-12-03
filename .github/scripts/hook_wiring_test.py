"""End-to-end test of the plugin's hook wiring.

Runs the exact command from hooks/hooks.json, the way Claude Code would, against
a real sealed experiment laid out on disk in a throwaway home directory, and
checks every gate decision. Standard library only.

    python .github/scripts/hook_wiring_test.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def hook_command() -> str:
    cfg = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    groups = cfg["hooks"]["PreToolUse"]
    assert len(groups) == 1, "expected one PreToolUse group"
    assert groups[0]["matcher"] == "Edit|Write|MultiEdit|NotebookEdit|Bash"
    return groups[0]["hooks"][0]["command"].replace("${CLAUDE_PLUGIN_ROOT}", ROOT.as_posix())


def main() -> int:
    bash = shutil.which("bash")
    if not bash:
        print("bash not found")
        return 1
    cmd = hook_command()
    tmp = Path(tempfile.mkdtemp(prefix="msplug-"))
    home = tmp / "home"
    exp_dir = tmp / "project" / "experiments" / "demo"
    exps = home / ".claude" / "hooks" / "experiments"
    exps.mkdir(parents=True)
    exp_dir.mkdir(parents=True)

    prereg = exp_dir / "PRE_REGISTRATION.md"
    validator = exp_dir / "validator.py"
    ledger = exp_dir / "EXPERIMENT_LEDGER.md"
    transcript = tmp / "transcript.jsonl"
    prereg.write_text("# PRE_REGISTRATION\n\n## 16. Seal\n", encoding="utf-8")
    validator.write_text("THRESHOLD = 0.9\n", encoding="utf-8")
    transcript.write_text("", encoding="utf-8")

    def write_ledger(validator_state: str) -> None:
        ledger.write_text(
            "# EXPERIMENT_LEDGER - demo\n\n## Frozen-artifact deviation register\n\n"
            "| artifact | state | reason | logged-at |\n|---|---|---|---|\n"
            "| `PRE_REGISTRATION.md` | \U0001F512 frozen | - | 2026-12-03 |\n"
            f"| `validator.py` | {validator_state} | - | 2026-12-03 |\n",
            encoding="utf-8",
        )

    marker = exps / "demo-test.experiment.json"

    def arm(phase: str) -> None:
        marker.write_text(json.dumps({
            "schema_version": 1,
            "experiment_id": "demo-test",
            "experiment_dir": str(exp_dir),
            "prereg_path": str(prereg),
            "prereg_sealed": True,
            "frozen_paths": [str(prereg), str(validator)],
            "ledger_path": str(ledger),
            "section_anchor": "## Frozen-artifact deviation register",
            "phase": phase,
        }), encoding="utf-8")
        (exps / "REGISTRY.json").write_text(json.dumps({
            "schema_version": 1,
            "active_experiments": [{"experiment_id": "demo-test", "marker": str(marker), "phase": phase}],
        }), encoding="utf-8")

    def disarm() -> None:
        (exps / "REGISTRY.json").write_text(json.dumps({"schema_version": 1, "active_experiments": []}), encoding="utf-8")

    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), CLAUDE_PLUGIN_ROOT=ROOT.as_posix())

    def run(tool: str, tool_input: dict) -> tuple[int, str]:
        payload = json.dumps({"tool_name": tool, "tool_input": tool_input,
                              "transcript_path": str(transcript), "session_id": "test"})
        p = subprocess.run([bash, "-c", cmd], input=payload, capture_output=True,
                           text=True, encoding="utf-8", env=env, timeout=60)
        return p.returncode, p.stderr

    results = []

    def check(name: str, got: tuple[int, str], want_code: int, want_text: str = "") -> None:
        code, err = got
        ok = code == want_code and (want_text in err)
        results.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: exit {code}" + ("" if ok else f" | stderr: {err.strip()[:200]}"))

    write_ledger("\U0001F512 frozen")
    disarm()
    check("dormant: empty registry never blocks", run("Edit", {"file_path": str(validator)}), 0)

    arm("SEALED")
    check("freeze: edit to a frozen file is blocked", run("Edit", {"file_path": str(validator)}), 2, "BLOCK (freeze)")
    check("freeze: Write to the sealed pre-registration is blocked", run("Write", {"file_path": str(prereg)}), 2, "BLOCK (freeze)")
    check("meta: the ledger itself stays writable", run("Edit", {"file_path": str(ledger)}), 0)
    check("meta: a .sha256 sidecar stays writable", run("Write", {"file_path": str(prereg) + ".sha256"}), 0)

    write_ledger("\U0001F527 deviating")
    check("deviation: logged deviation allows the edit", run("Edit", {"file_path": str(validator)}), 0)
    write_ledger("✅ resolved")
    check("resolved: re-frozen after resolution", run("Edit", {"file_path": str(validator)}), 2, "BLOCK (freeze)")

    arm("RUNNING")
    run_cmd = {"command": f'python run.py --out "{exp_dir.as_posix()}/results"'}
    check("cold-start: run call blocked before re-reading", run("Bash", run_cmd), 2, "BLOCK (cold-start)")
    reads = [{"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": str(prereg)}},
        {"type": "tool_use", "name": "Read", "input": {"file_path": str(ledger)}}]}}]
    transcript.write_text("\n".join(json.dumps(r) for r in reads) + "\n", encoding="utf-8")
    check("cold-start: allowed after re-reading both files", run("Bash", run_cmd), 0)

    check("unrelated: shell command outside the experiment is allowed", run("Bash", {"command": "ls"}), 0)

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(results)
    print(f"{passed}/{len(results)} hook-wiring checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
