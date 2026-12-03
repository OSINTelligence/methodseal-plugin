#!/usr/bin/env python3
"""PreToolUse hook -- experiment_gate.

Part of the MethodSeal v1.0.0 (see README.md, docs/PORTING.md).

Mechanical Layer-3 brake for the hashed/sealed experiment workflow: turns the
experiment skill's freeze + cold-start discipline into a hard PreToolUse bind.

Implements two gates over the experiments declared in
~/.claude/hooks/experiments/REGISTRY.json (the /experiment skill is the
authoritative writer; this hook is a read-only consumer; dormant when empty):

GATE 1 -- FREEZE + DEVIATION (the core integrity invariant; spec §3.1)
  Once an experiment's PRE_REG is HASH-FIRST sealed (marker prereg_sealed=true),
  an Edit/Write/MultiEdit/NotebookEdit whose target is one of the experiment's
  declared frozen_paths (pre-reg / validator / analysis code / eval-bank manifest)
  is BLOCKED unless the experiment ledger carries an OPEN deviation row (state
  cell contains 🔧) for that artifact. The sanctioned path to touch a frozen
  artifact is /experiment Mode C: narrate the deviation in decisions.md + flip the
  ledger row to "🔧 deviating" -> then the corrigendum edit is allowed. This makes
  the silent-patch path -- "would have silently patched the validator, re-run, and
  reported a clean win" -- mechanically unreachable.

GATE 2 -- COLD-START RESUME (multi-day; session-scoped transcript scan; spec §3.2)
  While an experiment is RUNNING, an experiment-touching build call -- a Bash whose
  command references the experiment_dir, OR a non-meta edit under the experiment_dir
  -- is BLOCKED until BOTH the PRE_REG and the ledger have been re-Read in this
  session's transcript tail (re-ground a long run from truth, not lossy memory).

ALWAYS ALLOWED (never deadlocked)
  - Reads (never in the matcher).
  - Any edit under ~/.claude/** (gate-infra self-exclude).
  - The experiment's own ledger / decisions.md / *.sha256 sidecar (so a deviation
    or a seal can always be written).
  - Edits to NON-frozen run-output artifacts (telemetry / manifests) when not
    cold-start-gated.

DEFENSIVE DESIGN
  - Fires on Edit|Write|MultiEdit|NotebookEdit|Bash; ALL exceptions -> allow
    (fail-open: a false write-block is worse than a missed enforcement).
  - 15s SIGALRM ceiling (Unix only; hasattr-guarded no-op on Windows).
  - Registry / marker / ledger parse failure -> that experiment has no opinion
    (fail-open). The deterministic strength is: readable ledger + no 🔧 row -> BLOCK.
  - Transcript scan TAIL-BOUNDED so the dormant common path stays cheap.
  - No bypass mode and no env override by design. To disable enforcement, edit or
    remove this hook file directly.

INPUT CONTRACT (the only runtime-specific surface -- see README Pattern B)
  stdin: one JSON object, e.g.
           {"tool_name": "Edit",
            "tool_input": {"file_path": "/abs/path/validator.py"},
            "transcript_path": "/abs/path/session.jsonl"}   # optional
         A shell call carries {"command": "..."} in tool_input instead of file_path.
         transcript_path is a JSONL log of this session's tool_use blocks; without
         it GATE 1 (freeze) still binds and GATE 2 (cold-start) cannot be satisfied.
  exit:  0 = allow the tool call, 2 = block it (stderr text is shown to the operator).
  To port this to another agent runtime, adapt only those two ends; everything
  between them is runtime-independent.

SMOKE-CHECK:  python ~/.claude/hooks/experiment_gate.py --smoke-check
"""
from __future__ import annotations

import json
import os
import re
import signal
import sys
from pathlib import Path
from typing import Any, Iterator

__version__ = "1.0.0"

HOOK_WALL_CLOCK_SECONDS = 15
GATED_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit", "Bash")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
TAIL_MAX_BYTES = 2_000_000
TAIL_MAX_LINES = 800

HOOKS_DIR = Path.home() / ".claude" / "hooks"
EXPERIMENTS_DIR = HOOKS_DIR / "experiments"
REGISTRY_FILE = EXPERIMENTS_DIR / "REGISTRY.json"

DEVIATING_EMOJI = "\U0001F527"   # 🔧
FROZEN_EMOJI = "\U0001F512"      # 🔒
RESOLVED_EMOJI = "\u2705"        # ✅
DEFAULT_SECTION_ANCHOR = "## Frozen-artifact deviation register"


def _wall_clock_handler(signum: int, frame: Any) -> None:
    sys.stderr.write("[experiment_gate] WARN: wall-clock exceeded; allowing\n")
    sys.exit(0)


def _norm(p: str) -> str:
    """Absolute + expanduser + normcase (Windows case-insensitive) for comparison."""
    try:
        return os.path.normcase(os.path.abspath(os.path.expanduser(p)))
    except Exception:
        return p or ""


def _safe_load_json(path: Path):
    try:
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _read_tail_lines(path: str) -> list[str]:
    try:
        p = Path(path)
        if not p.is_file():
            return []
        size = p.stat().st_size
        with p.open("rb") as fh:
            if size > TAIL_MAX_BYTES:
                fh.seek(size - TAIL_MAX_BYTES)
                fh.readline()
            data = fh.read()
        lines = data.decode("utf-8", errors="replace").splitlines()
        return lines[-TAIL_MAX_LINES:] if len(lines) > TAIL_MAX_LINES else lines
    except Exception:
        return []


def _walk_tool_use_blocks(entry: Any) -> Iterator[dict]:
    if isinstance(entry, dict):
        if entry.get("type") == "tool_use" or (
            "name" in entry and ("input" in entry or "tool_input" in entry)
        ):
            yield entry
        for v in entry.values():
            yield from _walk_tool_use_blocks(v)
    elif isinstance(entry, list):
        for item in entry:
            yield from _walk_tool_use_blocks(item)


def _iter_tool_uses(lines: list[str]) -> Iterator[tuple[str, dict]]:
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        for block in _walk_tool_use_blocks(entry):
            name = block.get("name") or block.get("tool") or ""
            inp = block.get("input") or block.get("tool_input") or {}
            if not isinstance(inp, dict):
                inp = {}
            yield str(name), inp


# ── registry + marker loading ────────────────────────────────────────────────

def _collect_experiments() -> list[dict]:
    """Return per-experiment dicts merging the registry entry + its marker.
    Empty list = dormant. Fail-open: skip any entry whose marker is unreadable."""
    out: list[dict] = []
    reg = _safe_load_json(REGISTRY_FILE)
    if not isinstance(reg, dict):
        return out
    active = reg.get("active_experiments", []) or []
    if not isinstance(active, list):
        return out
    for entry in active:
        if not isinstance(entry, dict):
            continue
        mp = entry.get("marker")
        marker = _safe_load_json(Path(os.path.abspath(os.path.expanduser(mp)))) if isinstance(mp, str) else None
        if not isinstance(marker, dict):
            continue
        # registry phase wins if present (auto_marker-style currency); else marker phase
        marker["phase"] = entry.get("phase") or marker.get("phase") or "DESIGN"
        out.append(marker)
    return out


# ── ledger parsing ────────────────────────────────────────────────────────────

def _ledger_artifact_state(ledger_text: str, section_anchor: str, artifact_basename: str) -> str | None:
    """Return the STATE cell of the deviation-register row whose first cell
    references `artifact_basename`, or None if the section/row is absent."""
    i = ledger_text.find(section_anchor)
    if i < 0:
        return None
    rest = ledger_text[i + len(section_anchor):]
    j = rest.find("\n## ")
    section = rest[:j] if j >= 0 else rest
    bn = artifact_basename.lower()
    for line in section.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if "---" in cells[0]:          # separator row
            continue
        if bn in cells[0].lower():
            return cells[1]
    return None


def _is_open_deviation(state_cell: str | None) -> bool:
    return bool(state_cell) and DEVIATING_EMOJI in state_cell


def _frozen_open_deviation(marker: dict, artifact_abs: str) -> bool:
    """True iff the experiment ledger has an OPEN (🔧) row for `artifact_abs`.
    Fail-open to True (allow) only when the ledger file is unreadable; a
    readable ledger lacking a 🔧 row returns False (-> BLOCK)."""
    ledger_path = marker.get("ledger_path")
    if not isinstance(ledger_path, str) or not ledger_path:
        return True  # malformed marker -> fail-open
    try:
        text = Path(os.path.abspath(os.path.expanduser(ledger_path))).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return True  # unreadable ledger -> fail-open
    anchor = marker.get("section_anchor") or DEFAULT_SECTION_ANCHOR
    state = _ledger_artifact_state(text, anchor, os.path.basename(artifact_abs))
    return _is_open_deviation(state)


# ── path classification ───────────────────────────────────────────────────────

def _is_self_excluded(fp: str) -> bool:
    return bool(fp) and "/.claude/" in fp.replace("\\", "/")


def _is_meta_path(target_abs: str, marker: dict) -> bool:
    """The experiment's own ledger / decisions.md / *.sha256 sidecar — always
    writable so deviations + seals can be authored."""
    if target_abs.endswith(".sha256"):
        return True
    if os.path.basename(target_abs).lower() == "decisions.md":
        return True
    lp = marker.get("ledger_path")
    if isinstance(lp, str) and lp and _norm(lp) == target_abs:
        return True
    return False


def _frozen_paths_norm(marker: dict) -> set[str]:
    fps = marker.get("frozen_paths", []) or []
    return {_norm(p) for p in fps if isinstance(p, str) and p}


def _under_dir(target_abs: str, dir_path: str) -> bool:
    if not dir_path:
        return False
    d = _norm(dir_path)
    return target_abs == d or target_abs.startswith(d + os.sep) or target_abs.startswith(d + "/")


def _command_touches_dir(command: str, dir_path: str) -> bool:
    """True if a Bash command string references the experiment_dir (by full
    normalized path OR by its distinctive basename)."""
    if not command or not dir_path:
        return False
    c = command.replace("\\", "/").lower()
    d = dir_path.replace("\\", "/").lower()
    if d and d in c:
        return True
    base = os.path.basename(dir_path.rstrip("/\\")).lower()
    return bool(base) and base in c


def _read_seen(seq: list[tuple[str, dict]], path: str) -> bool:
    """True if a Read of `path` (by basename OR abspath) appears in the tail."""
    if not path:
        return False
    base = os.path.basename(path).lower()
    pnorm = _norm(path)
    for name, inp in seq:
        if name != "Read":
            continue
        fp = inp.get("file_path")
        if not isinstance(fp, str) or not fp:
            continue
        if os.path.basename(fp).lower() == base or _norm(fp) == pnorm:
            return True
    return False


def _coldstart_satisfied(seq: list[tuple[str, dict]], prereg_path: str, ledger_path: str) -> bool:
    """Re-grounded iff BOTH the PRE_REG and the ledger were re-Read in the tail."""
    return _read_seen(seq, prereg_path) and _read_seen(seq, ledger_path)


# ── pure decision core (unit-testable) ────────────────────────────────────────

def _decide(incoming_self_excluded: bool,
            target_is_frozen: bool, frozen_open_deviation: bool,
            coldstart_armed: bool, coldstart_satisfied: bool,
            incoming_touches_experiment: bool) -> bool:
    """True = BLOCK, False = allow."""
    if incoming_self_excluded:
        return False
    if target_is_frozen and not frozen_open_deviation:
        return True                       # FREEZE gate: post-seal edit, no logged deviation
    if coldstart_armed and (not coldstart_satisfied) and incoming_touches_experiment:
        return True                       # COLD-START gate: resume a RUNNING run un-regrounded
    return False


def _freeze_reason(exp_id, artifact_abs, ledger_path) -> str:
    return (
        f"[experiment_gate] BLOCK (freeze): {os.path.basename(artifact_abs)} is a FROZEN "
        f"artifact of sealed experiment '{exp_id}'. Post-seal edits to frozen methodology "
        "(pre-reg / validator / analysis / eval-bank) are blocked to prevent a silent patch "
        "-- the discipline IS the finding. Sanctioned path = /experiment Mode C: "
        f"narrate the deviation in decisions.md + flip this artifact's row in {ledger_path} to "
        "'🔧 deviating' (strikethrough + corrigendum), THEN re-try the edit. "
        "To disable enforcement, edit or remove this hook file directly."
    )


def _coldstart_reason(exp_id, prereg_path, ledger_path) -> str:
    return (
        f"[experiment_gate] BLOCK (cold-start): experiment '{exp_id}' is RUNNING but this "
        "session has not re-grounded it. Re-Read the PRE_REG and the ledger before resuming "
        f"the run -- Read {prereg_path} AND {ledger_path}, then re-try. A multi-day run is "
        "resumed from truth, not lossy memory. See the experiment skill, Mode B."
    )


def main() -> int:
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _wall_clock_handler)
        if hasattr(signal, "alarm"):
            signal.alarm(HOOK_WALL_CLOCK_SECONDS)
    try:
        raw = sys.stdin.read()
        if not raw:
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return 0
        tool_name = str(payload.get("tool_name") or "")
        if tool_name not in GATED_TOOLS:
            return 0
        tool_input = payload.get("tool_input") or {}
        if not isinstance(tool_input, dict):
            tool_input = {}
        transcript_path = str(payload.get("transcript_path") or "")

        experiments = _collect_experiments()
        if not experiments:
            return 0  # dormant: no active experiments

        in_fp = str(tool_input.get("file_path") or "")
        in_cmd = str(tool_input.get("command") or "")
        target_abs = _norm(in_fp) if in_fp else ""
        incoming_self_excluded = _is_self_excluded(in_fp)
        is_edit = tool_name in EDIT_TOOLS

        seq = list(_iter_tool_uses(_read_tail_lines(transcript_path))) if transcript_path else []

        block = False
        reason = ""
        # GATE 1 — freeze + deviation (edit-tools only)
        if is_edit and target_abs and not incoming_self_excluded:
            for m in experiments:
                if not m.get("prereg_sealed"):
                    continue
                if _is_meta_path(target_abs, m):
                    continue
                if target_abs in _frozen_paths_norm(m):
                    open_dev = _frozen_open_deviation(m, target_abs)
                    if _decide(False, True, open_dev, False, False, False):
                        block = True
                        reason = _freeze_reason(m.get("experiment_id", "?"), target_abs, m.get("ledger_path", "<ledger>"))
                        break

        # GATE 2 — cold-start resume (Bash command, or non-meta edit under experiment_dir)
        if not block and not incoming_self_excluded:
            for m in experiments:
                if str(m.get("phase") or "").upper() != "RUNNING":
                    continue
                exp_dir = m.get("experiment_dir") or ""
                prereg = m.get("prereg_path") or ""
                ledger = m.get("ledger_path") or ""
                if tool_name == "Bash":
                    touches = _command_touches_dir(in_cmd, exp_dir)
                elif is_edit and target_abs:
                    touches = _under_dir(target_abs, exp_dir) and not _is_meta_path(target_abs, m)
                else:
                    touches = False
                if not touches:
                    continue
                satisfied = _coldstart_satisfied(seq, prereg, ledger)
                if _decide(False, False, False, True, satisfied, True):
                    block = True
                    reason = _coldstart_reason(m.get("experiment_id", "?"), prereg or "<prereg>", ledger or "<ledger>")
                    break

        if block:
            sys.stderr.write(reason + "\n")
            return 2
        return 0
    except Exception as e:
        sys.stderr.write(f"[experiment_gate] WARN: swallowed {type(e).__name__}: {e}\n")
        return 0
    finally:
        if hasattr(signal, "alarm"):
            signal.alarm(0)


def _smoke_check() -> int:
    passed = total = 0

    def check(name, cond):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        print("  [%s] %s" % ("PASS" if cond else "FAIL", name))

    dev = DEVIATING_EMOJI
    frz = FROZEN_EMOJI
    res = RESOLVED_EMOJI

    ledger = "\n".join([
        "# EXPERIMENT_LEDGER",
        "",
        DEFAULT_SECTION_ANCHOR,
        "",
        "| artifact | state | reason | logged-at |",
        "|---|---|---|---|",
        "| `validator.py` | %s frozen | - | - |" % frz,
        "| `analysis.py` | %s deviating | schema collision | 2026-06-16 |" % dev,
        "| `eval_bank_manifest.json` | %s resolved | reconciled | 2026-06-16 |" % res,
        "",
        "## Next section",
        "| analysis.py | should-not-match-here | x | y |",
    ])

    # ledger parsing
    check("ledger validator.py -> frozen", FROZEN_EMOJI in (_ledger_artifact_state(ledger, DEFAULT_SECTION_ANCHOR, "validator.py") or ""))
    check("ledger analysis.py -> deviating", _is_open_deviation(_ledger_artifact_state(ledger, DEFAULT_SECTION_ANCHOR, "analysis.py")))
    check("ledger eval_bank -> resolved (not open)", not _is_open_deviation(_ledger_artifact_state(ledger, DEFAULT_SECTION_ANCHOR, "eval_bank_manifest.json")))
    check("ledger missing artifact -> None", _ledger_artifact_state(ledger, DEFAULT_SECTION_ANCHOR, "ghost.py") is None)
    check("ledger stops at next section", _ledger_artifact_state(ledger, DEFAULT_SECTION_ANCHOR, "analysis.py").strip().startswith(DEVIATING_EMOJI))
    check("ledger no-anchor -> None", _ledger_artifact_state("no register here", DEFAULT_SECTION_ANCHOR, "validator.py") is None)
    check("is_open_deviation None -> False", _is_open_deviation(None) is False)

    # marker helpers
    marker = {
        "experiment_id": "my-project-2026-01-15-a3f7",
        "prereg_sealed": True,
        "frozen_paths": ["/proj/exp/PRE_REGISTRATION.md", "/proj/exp/validator.py"],
        "ledger_path": "/proj/exp/EXPERIMENT_LEDGER.md",
        "experiment_dir": "/proj/exp",
        "prereg_path": "/proj/exp/PRE_REGISTRATION.md",
        "phase": "RUNNING",
    }
    fps = _frozen_paths_norm(marker)
    check("frozen_paths_norm has validator", _norm("/proj/exp/validator.py") in fps)
    check("meta: ledger is meta", _is_meta_path(_norm("/proj/exp/EXPERIMENT_LEDGER.md"), marker) is True)
    check("meta: decisions.md is meta", _is_meta_path(_norm("/proj/exp/decisions.md"), marker) is True)
    check("meta: .sha256 is meta", _is_meta_path(_norm("/proj/exp/PRE_REGISTRATION.md.sha256"), marker) is True)
    check("meta: validator NOT meta", _is_meta_path(_norm("/proj/exp/validator.py"), marker) is False)

    # path helpers
    check("self-excluded ~/.claude true", _is_self_excluded("/c/Users/j/.claude/hooks/x.py") is True)
    check("self-excluded project false", _is_self_excluded("/proj/exp/validator.py") is False)
    check("under_dir true", _under_dir(_norm("/proj/exp/sub/x.txt"), "/proj/exp") is True)
    check("under_dir false (sibling)", _under_dir(_norm("/proj/expother/x.txt"), "/proj/exp") is False)
    check("command touches dir (full path)", _command_touches_dir("venv/python run.py --out /proj/exp/run", "/proj/exp") is True)
    check("command touches dir (basename)", _command_touches_dir("python driver.py exp", "/proj/exp") is True)
    check("command no touch", _command_touches_dir("git status", "/proj/exp") is False)

    # read-seen / cold-start
    seq_grounded = [("Read", {"file_path": "/proj/exp/PRE_REGISTRATION.md"}),
                    ("Read", {"file_path": "/proj/exp/EXPERIMENT_LEDGER.md"})]
    seq_partial = [("Read", {"file_path": "/proj/exp/PRE_REGISTRATION.md"})]
    check("read_seen by basename", _read_seen(seq_partial, "/other/PRE_REGISTRATION.md") is True)
    check("coldstart satisfied (both)", _coldstart_satisfied(seq_grounded, "/proj/exp/PRE_REGISTRATION.md", "/proj/exp/EXPERIMENT_LEDGER.md") is True)
    check("coldstart NOT satisfied (ledger missing)", _coldstart_satisfied(seq_partial, "/proj/exp/PRE_REGISTRATION.md", "/proj/exp/EXPERIMENT_LEDGER.md") is False)
    check("coldstart NOT satisfied (empty)", _coldstart_satisfied([], "/proj/exp/PRE_REGISTRATION.md", "/proj/exp/EXPERIMENT_LEDGER.md") is False)

    # frozen_open_deviation (uses a real temp ledger)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        lp = os.path.join(td, "EXPERIMENT_LEDGER.md")
        with open(lp, "w", encoding="utf-8") as fh:
            fh.write(ledger)
        m2 = {"ledger_path": lp, "section_anchor": DEFAULT_SECTION_ANCHOR}
        check("frozen_open_deviation: validator frozen -> False", _frozen_open_deviation(m2, os.path.join(td, "validator.py")) is False)
        check("frozen_open_deviation: analysis deviating -> True", _frozen_open_deviation(m2, os.path.join(td, "analysis.py")) is True)
        m3 = {"ledger_path": os.path.join(td, "nope.md"), "section_anchor": DEFAULT_SECTION_ANCHOR}
        check("frozen_open_deviation: unreadable ledger -> True (fail-open)", _frozen_open_deviation(m3, os.path.join(td, "validator.py")) is True)

    # registry loading
    check("collect_experiments empty on missing registry-ish", isinstance(_collect_experiments(), list))

    # _decide truth table
    check("decide: self-excluded -> allow", _decide(True, True, False, True, False, True) is False)
    check("decide: frozen + no deviation -> BLOCK", _decide(False, True, False, False, False, False) is True)
    check("decide: frozen + open deviation -> allow", _decide(False, True, True, False, False, False) is False)
    check("decide: coldstart armed+unsat+touches -> BLOCK", _decide(False, False, False, True, False, True) is True)
    check("decide: coldstart satisfied -> allow", _decide(False, False, False, True, True, True) is False)
    check("decide: coldstart not-touching -> allow", _decide(False, False, False, True, False, False) is False)
    check("decide: nothing -> allow", _decide(False, False, False, False, False, False) is False)

    print("\n%s -- %d/%d cases" % ("PASS" if passed == total else "FAIL", passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke-check":
        sys.exit(_smoke_check())
    sys.exit(main())
