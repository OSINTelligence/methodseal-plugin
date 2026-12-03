---
name: experiment
description: 'Hashed/sealed experiment workflow framework. Auto-invoke when the operator asks to — "start an experiment", "pre-register", "design an experiment", "seal the pre-reg", "run the eval/ablation", "log a deviation", "amend the experiment", "post-run integrity", "final seal the run", "resume the experiment", or describes a multi-day experiment (eval / ablation / training run / any empirical study) that must stay scientifically frozen. Drives five modes (A design+seal / B resume+cold-start / C deviation+amendment / D post-run-integrity+final-seal / E status), supports concurrent experiments via REGISTRY.json, HASH-FIRST seals the pre-registration, declares frozen_paths, and arms experiment_gate.py for hard freeze + cold-start enforcement. Author-only: experiment-class work is not delegated to sub-agents (an agent''s unverified claim about a sealed hash is the exact failure this prevents).'
allowed-tools: Read Edit Write Bash Grep Glob AskUserQuestion
---

# /methodseal:experiment — hashed/sealed experiment workflow

**Package:** MethodSeal v1.0.0, Claude Code plugin packaging · **Spec:** `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md`
v1.1 · **Docs:** [USAGE](https://github.com/OSINTelligence/MethodSeal/blob/v1.0.0/docs/USAGE.md) (lifecycle), [OUTPUTS](https://github.com/OSINTelligence/MethodSeal/blob/v1.0.0/docs/OUTPUTS.md) (every artifact + field).

Drives an experiment (eval / ablation / training run / any empirical study) across
its full lifecycle — **pre-register → HASH-FIRST seal → run → post-run integrity →
final seal** — with the scientific methodology cryptographically frozen before any
results exist and mechanically protected from silent mutation afterward.
The author is the ground-truth verifier; sub-agents are not dispatched for
experiment-class work, because an agent's unverified claim about a frozen artifact
or a hash is the exact failure class this discipline prevents.

## Spec reference (load-bearing)

This skill implements `EXPERIMENT_DISCIPLINE.md` (bundled at `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md`) v1.1. **When skill body
and spec disagree, the spec wins.** Read the spec end-to-end on first activation
each session. Critical sections: §0 (the 5 failure classes) · §0.1 (enforcement-first)
· §2 (registry + marker schema + experiment-id) · §3 (hook protocol — freeze+deviation
+ cold-start) · §4 (artifact structure + canonical seal) · §5 (the five modes) · §6
(no-agents).

## Three-layer architecture

1. **Policy** — never cite or propagate a hash you did not compute in the current
   session; treat sealed pre-registration and validator files as append-only
   (corrigenda, never in-place edits).
2. **Workflow (skill)** — THIS skill. Five modes; authoritative writer of the
   registry + per-experiment marker + the experiment ledger.
3. **Enforcement (hook)** — `${CLAUDE_PLUGIN_ROOT}/experiment_gate.py` (PreToolUse, registered
   automatically by this plugin's `hooks/hooks.json`). Reads the registry on every gated event; **freeze + deviation-gate**
   (post-seal edits to `frozen_paths` blocked unless a `🔧 deviating` ledger row
   authorizes) + **cold-start resume gate** (a RUNNING experiment's build/run calls
   blocked until the PRE_REG + ledger are re-Read this session). Fail-open; dormant
   when the registry is empty.

## When to invoke

Reach for it when the operator wants to design / seal / run / resume / deviate-from /
final-seal an experiment. Don't reach for it for a generic script run with no
pre-registration, or a routine doc/lint task. When in doubt, ASK before invoking —
Mode A scaffolds files + arms the hook.

## Marker layout (the skill is the AUTHORITATIVE writer; the hook is read-only)

```
~/.claude/hooks/experiments/
├── REGISTRY.json                        (always present once /experiment runs once)
└── <experiment-id>.experiment.json      (one per active experiment)
```

Plus, in the project experiment dir (`experiments/<experiment-name>/` by default —
any directory in your project works): the `PRE_REGISTRATION.md` (+ `.sha256`),
`EXPERIMENT_LEDGER.md` (the deviation register the hook parses), `decisions.md`
(free-form deviation narrative), and run artifacts.

`<experiment-id>` = `<project-slug>-<YYYY-MM-DD>-<short-hex>` (slug = lowercase
project-root basename, `_`→`-`; hex = `python -c "import secrets;print(secrets.token_hex(2))"`).
Never hand-curate the registry / marker — the skill is the single writer (hand-edits
desync the hook).

## Five modes

### Mode A — design + seal a new experiment

```
/methodseal:experiment <experiment-name>
```

1. **Confirm scope + resolve project root** (`git rev-parse --show-toplevel`).
   `experiment_dir = <root>/experiments/<experiment-name>/` (or wherever you keep
   experiment artifacts).
2. **Scope-overlap check.** Read REGISTRY.json; if any active experiment's
   `experiment_dir`/`frozen_paths` overlaps the new scope → AskUserQuestion.
3. **Compute `<experiment-id>`** per the rule above.
4. **Scaffold `experiment_dir/`** + author **`PRE_REGISTRATION.md`** from the
   16-section template (spec §4.1): §1 scope · §2 hypotheses H1..Hn · §4 validator +
   eval-bank + sampling params · §5 frozen-set / gate discipline · §6 analysis plan +
   post-hoc policy · §9 thresholds · §11 deviation-ledger pointer · §16 Seal (the
   LAST section; the canonical hash covers bytes `0..^## 16. Seal`). **Operator
   ratifies the hypotheses (H1..Hn) BEFORE the seal** — pre-registration is
   pre-results by definition.
5. **Author `EXPERIMENT_LEDGER.md`** with the exact deviation-register shape the
   hook parses:

   ```markdown
   # EXPERIMENT_LEDGER — <experiment-id>

   ## Frozen-artifact deviation register

   > Every frozen artifact starts 🔒 frozen at seal. To touch one post-seal:
   > flip its row to 🔧 deviating (Mode C) + narrate in decisions.md, edit as a
   > corrigendum, then 🔒/✅ resolve. The experiment_gate.py hook reads this table.

   | artifact | state | reason | logged-at |
   |---|---|---|---|
   | `PRE_REGISTRATION.md` | 🔒 frozen | — | <seal-ISO> |
   | `<validator>.py` | 🔒 frozen | — | <seal-ISO> |
   | `<analysis>.py` | 🔒 frozen | — | <seal-ISO> |
   | `<eval_bank_manifest>.json` | 🔒 frozen | — | <seal-ISO> |
   ```

   The **first column carries the artifact basename in backticks** (the hook matches
   `os.path.basename(target)` against cell-0). The **second column's state cell**
   carries the emoji (`🔒 frozen` / `🔧 deviating` / `✅ resolved`).
6. **HASH-FIRST seal the pre-reg.** Run `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <prereg_path>`
   (bundled), which LF-normalizes the bytes, hashes bytes `0..^## 16. Seal`
   (rstrip+`\n`, SHA-256), and writes the `.sha256` sidecar atomically. Capture the
   hex. **Never cite a hash not computed in this invocation.**
7. **Write the per-experiment marker** `~/.claude/hooks/experiments/<id>.experiment.json`
   (absolute paths throughout):

   ```json
   {
     "schema_version": 1,
     "experiment_id": "<id>",
     "experiment_dir": "<abs>",
     "prereg_path": "<abs>",
     "prereg_sealed": true,
     "prereg_sha256": "<hex from step 6>",
     "prereg_seal_algorithm": "seal_prereg.py: LF-norm bytes 0..^## NN. Seal, rstrip+\\n, SHA-256 UTF-8",
     "frozen_paths": ["<abs prereg>", "<abs validator.py>", "<abs analysis.py>", "<abs eval_bank_manifest.json>"],
     "ledger_path": "<abs EXPERIMENT_LEDGER.md>",
     "section_anchor": "## Frozen-artifact deviation register",
     "phase": "SEALED",
     "project_root": "<abs>",
     "started_at": "<ISO-8601 UTC>",
     "operator": "<your-name>"
   }
   ```

   `prereg_sealed: true` + this marker existing = **the freeze-gate now enforces**
   for every path in `frozen_paths`.
8. **Update REGISTRY.json** — append `{experiment_id, marker (abs), experiment_dir
   (abs), prereg_path (abs), phase: "SEALED", started_at}`; atomic write (tmp +
   os.replace). Create `{"schema_version": 1, "active_experiments": []}` first if absent.
9. **Arm-time ledger-parser smoke-check** (the hook parser is fail-open by design, so
   make drift loud at arm-time):

   ```bash
   python -X utf8 -c "import sys,pathlib; sys.path.insert(0,r'${CLAUDE_PLUGIN_ROOT}'); from experiment_gate import _ledger_artifact_state; t=open(r'<abs EXPERIMENT_LEDGER.md>',encoding='utf-8').read(); rows=[l for l in t.splitlines() if l.strip().startswith('|') and '`' in l]; assert rows, 'no parseable rows'; print('LEDGER_PARSER_SMOKE PASS:',len(rows),'rows')"
   ```

   On FAIL: do NOT rely on the gate; fix the ledger shape vs `_ledger_artifact_state`.
10. **Report** — experiment-id · prereg sha256 · frozen_paths · "freeze armed".

### Mode B — resume / cold-start

```
/methodseal:experiment --resume <experiment-id>     # or no-arg auto-detect from REGISTRY
```

1. Load REGISTRY; pick the experiment (1 active → confirm; >1 → AskUserQuestion).
2. **Re-Read the PRE_REG AND the EXPERIMENT_LEDGER end-to-end** (this is what
   SATISFIES the cold-start gate §3.2 — the hook checks the transcript tail for both
   reads before allowing run/build calls). Also read the latest run-state
   (`decisions.md` / latest `run_manifest.json`).
3. On starting/continuing the run, promote the marker + REGISTRY `phase` to
   `RUNNING` (atomic write). Continue at the run/analysis point.

### Mode C — log a deviation / amendment (the ONLY sanctioned path to touch a frozen artifact)

```
/methodseal:experiment --deviate <experiment-id>     # or --amend
```

This is the documented alternative to silently patching a frozen artifact (spec §0):

1. **Narrate the deviation in `decisions.md`** — what changed, why, how severe, and
   the impact on each hypothesis (the free-form audit-trail entry).
2. **Flip the artifact's `EXPERIMENT_LEDGER.md` row to `🔧 deviating`** (with reason +
   logged-at). The ledger is NOT a frozen artifact, so this edit is always allowed.
   *Now* the freeze-gate permits a corrigendum edit of that one artifact.
3. **Edit the frozen artifact as a corrigendum** — strikethrough the affected prior
   text + append the corrigendum; NEVER mutate frozen-at-seal content in place.
4. **Resolve the row to `✅ resolved`** when done (re-freezes that artifact).
5. **Amendment sub-flow:** for a scope change, author `AMENDMENT_N.md` + co-seal
   HASH-FIRST via `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <amendment>`; add it to `frozen_paths`
   + seed its ledger row `🔒 frozen`.

### Mode D — post-run integrity + final seal

```
/methodseal:experiment --finalseal <experiment-id>
```

1. **Compute the integrity envelope** — `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <each run artifact>`
   (run_manifest.json, telemetry, summary); author `POST_RUN_INTEGRITY.md`
   recording every SHA-256 (computed-at-claim).
2. **Author `FINAL_SEAL.md`** — factual run headline + per-artifact SHA table +
   substrate invariants + verdict pointers (verdicts adjudicated separately,
   post-seal). Re-compute the pre-reg canonical self-hash in-session and record it
   (proves the methodology was unchanged through the run).
3. **(optional) Record a summary** of the run tally + integrity envelope wherever
   you keep notes.
4. **De-register** — remove the marker file AND the REGISTRY entry (leave
   `{"schema_version": 1, "active_experiments": []}` if last). **The freeze-gate
   disarms for this experiment.**
5. **Operator checkpoint.**

### Mode E — status / audit (read-only)

```
/methodseal:experiment --status
```

List active experiments + phase + frozen-path freshness (re-hash each frozen artifact
vs `prereg_sha256` / its sidecar; flag drift). No edits.

## Compaction-safe state machine

The on-disk files ARE the state machine: REGISTRY.json (active set + phase) + the
per-experiment marker (`prereg_sealed`, `frozen_paths`) + `EXPERIMENT_LEDGER.md` (open
deviations) + `decisions.md` (narrative). After compaction, resume via Mode B — the
cold-start gate forces the re-grounding read before any run call. Never act on a
multi-day run from memory.

## No-agents directive

Experiment design / sealing / running / deviation-logging / final-sealing are
author-only. Do not delegate them to sub-agents; the author is the verifier of every
hash. The operator may authorize per-engagement dispatch only via an explicit flag.

## Anti-patterns

- ❌ Citing a hash not computed in the current invocation.
- ❌ Editing a frozen artifact without first logging a deviation (the hook blocks;
  the silent-patch path is the integrity violation).
- ❌ Hand-curating REGISTRY.json / marker / ledger — the skill is the sole writer.
- ❌ Mutating frozen-at-seal content in place (strikethrough + corrigendum only).
- ❌ Resuming a RUNNING experiment without the cold-start re-read (the hook blocks).
- ❌ Bare `## SEAL` markers (line-anchored `## NN. Seal` only).
- ❌ Sealing the pre-reg before the operator ratifies the hypotheses.

## Files

- `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md` — the spec (why each gate exists; authority on conflict).
- `${CLAUDE_PLUGIN_ROOT}/experiment_gate.py` — the enforcement hook; this plugin registers it as a
  PreToolUse hook through `hooks/hooks.json`, so there is nothing to install by hand.
- `${CLAUDE_PLUGIN_ROOT}/seal_prereg.py` — the sealing routine (bundled).
- `REGISTRY.json` + `<id>.experiment.json` — auto-written to
  `~/.claude/hooks/experiments/`; the skill is the sole writer.
