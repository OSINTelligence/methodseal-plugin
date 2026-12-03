# EXPERIMENT_DISCIPLINE — Three-Layer Architecture for Hashed/Sealed Experiments

> **Companion files (bundled):** `experiment.md` (skill) · `experiment_gate.py` (hook) · `seal_prereg.py` (canonical seal algorithm) · `README.md` (install + use).
> **Reading discipline:** read header AND footer before any edit. The registry pattern is load-bearing — `~/.claude/hooks/experiments/REGISTRY.json` is source-of-truth; the skill is the authoritative writer, the hook a read-only consumer. The hook is fail-open by design — drift makes the gate dormant rather than blocking normal work.
> **Spec authority:** self (experiment-class enforcement layer). It is the experiment-class member of a larger enforcement-spec family in the author's ecosystem, and stands alone.
> **Core rules:** compute every hash at the moment of claim (never propagate a symbolic hash); change sealed artifacts only as corrigenda (strikethrough + append, never in-place).

> **Spec status.** v1.1 — shipped in MethodSeal v1.0.0. Applies to every experiment run under this discipline. Codifies the hashed/sealed workflow already practised across a published sovereign-research series (self-distillation, pruning, a specialist classifier, a governance layer) — turning a soft (memory + skill prose) discipline into a hard PreToolUse bind.

---

## 0. Why this spec exists

Every experiment under this discipline follows one lifecycle:

> **pre-register → HASH-FIRST seal → run → post-run integrity → final seal.**

Its scientific integrity rests on one promise: **the methodology is cryptographically frozen BEFORE any results exist, and is never silently mutated afterward.** Until now that promise was *soft* — held by policy memory and skill/spec prose. The record shows the promise failing exactly where soft rules fail — under drift, saturation, and compaction:

1. **Hash-propagation (2026-04-18).** A symbolic hash label (`815e0a35…`) was carried across ~20 documents as the PRE_REGISTRATION self-hash without ever being computed; no committed pre-reg byte-stream reproduced it under any documented algorithm. The compaction-summary delivery vector compounded the propagation across sessions. Corrected by a published correction notice; the canonical algorithm was restored in `seal_prereg.py`.
2. **Fabricated-hash hallucination.** A pre-reg §16 hex (`c5f00cbc…`) was written that had never been computed — a reference-vs-compliance failure; the operator caught it ("you have the hashing wrong"). Corrected with a placeholder + a lint-first inversion: never write a hash field until the hash exists.
3. **Marker-collision.** A `## SEAL` substring collided with inline prose; a `replace_all` mutated the prose references too. Fixed with a line-anchored `^## NN. Seal` MULTILINE regex.
4. **Schema-enum violation.** `status: SEALED` was written into a document whose frontmatter enum had no such value (`DRAFT/ACTIVE/CURRENT/SUPERSEDED/FROZEN`); corrected to `FROZEN` + `frozen_at`. The artifact violated the schema it claimed to follow.
5. **Doc-authored-under-saturation.** A handoff authored at end-of-session carried an unverified claim forward as ground-truth; saturation authoring is the **generator** of spec drift downstream.

The thesis is empirical: **only hard gates bind**; soft governance "is a warning that gets ignored." The proof came from a sibling gate — soft reminders to re-read a handoff after compaction were ignored until they were hard-gated, and then the drift collapsed. This spec applies the **defense-in-depth** pattern to experiment work: policy + workflow (skill) + enforcement (hook), no single layer load-bearing.

**The model of the discipline working** comes from a published run's final seal: a pre-reg/validator schema collision was caught **mid-run**, logged in `decisions.md`, and the validator was **NOT patched** — *"A non-pre-registered workflow would have silently patched the validator, re-run, and reported a clean win. The discipline is the finding."* This spec makes that outcome the only mechanically-permitted one.

---

## 0.1 Enforcement-first design philosophy

> *"Hooks need to strongly enforce read and write discipline. Claude on rails. Always grounded in truth, not memory."* — operator, 2026-05-01.

The hook layer is load-bearing. Memory drifts; skills are markdown the model must remember to follow; only the hook fires deterministically at the tool-call boundary regardless of context state. Design discipline:

1. **Freeze at seal.** The moment a PRE_REGISTRATION is HASH-FIRST sealed and registered ACTIVE, the experiment's declared `frozen_paths` (pre-reg, validator, analysis code, eval-bank manifest) are protected. Registration IS the operator's explicit opt-in; the discipline is on rails until the experiment is final-sealed and de-registered.
2. **No silent patch — deviation-gate.** A post-seal Edit/Write to a frozen artifact is BLOCKED unless a deviation is first logged (a `decisions.md` entry + an OPEN ledger row for that artifact). This forces the §0 outcome — document, then change as a corrigendum — and makes the silent-patch path mechanically unreachable.
3. **Truth-from-source on every gate.** The hook reads the registry + the experiment ledger directly on every event — never cached. Post-compaction safety: the model's memory of "I sealed that" / "I logged that deviation" is not load-bearing; the files ARE the state machine.
4. **Cold-start gating (multi-day).** An experiment may span days and many sessions. On resume, build/run calls are gated until the PRE_REG + ledger + latest run-state have been re-read THIS session — the "truth not memory" rule for a long run whose state the model only thinks it remembers.
5. **HASH-FIRST, computed-at-claim.** Every hash is computed at the moment of the claim against current bytes and cited paired with path + size; never propagated from prior context, memory, or a compaction summary (failure class #1).
6. **No escape hatches.** No `--no-verify` / `--bypass` / `--force`; no mode file, no env-var bypass. The operator brake is a filesystem-direct edit/delete of the hook file — which leaves a hard paper trail in the diff.
7. **Fail-open.** Any parse error / unreadable registry / pathological cost → allow (exit 0). A false write-block on unrelated work is worse than a missed enforcement; the skill's arm-time smoke-check is where format drift fails loudly.

---

## 1. The three layers

### Layer 1 — Policy (memory)
**Mechanism.** Two standing rules in the agent's own policy layer: HASH-FIRST (every hash computed at the moment of claim, never propagated) + sealed-artifact handling (a sealed artifact changes only by strikethrough + corrigendum). **Failure mode.** Model drifts under saturation / long multi-day runs / compaction.

### Layer 2 — Workflow (skill)
**Mechanism.** `experiment.md` — `/experiment <scope>` or natural-language triggers. Five modes (A design+seal / B resume+cold-start / C deviation+amendment / D post-run-integrity+final-seal / E status). Scaffolds the experiment dir + PRE_REGISTRATION, runs the canonical HASH-FIRST seal, writes the per-experiment marker (Layer 3 input), and walks the lifecycle with the discipline embedded. **Failure mode.** Skill body is markdown the model still has to follow — same drift class as Layer 1, higher signal at invocation.

### Layer 3 — Enforcement (hook)
**Mechanism.** `~/.claude/hooks/experiment_gate.py` (PreToolUse on `Edit|Write|MultiEdit|NotebookEdit|Bash`). Reads `~/.claude/hooks/experiments/REGISTRY.json` on every gated event and iterates every active experiment. **Properties.** Hard enforcement at the tool-call boundary; dormant when the registry is missing/empty (zero false positives on normal work); fail-open on parse errors; SIGALRM wall-clock ceiling (Unix; `hasattr`-guarded no-op on Windows, relying on Claude Code's own hook timeout); tail-bounded transcript scan; self-excludes `~/.claude/**` plus the ledger, `decisions.md`, and `*.sha256` sidecar paths. **Failure mode.** Marker out of sync with a hand-edited ledger; section-anchor drift — all mitigated by fail-open + self-exclusion + the skill's authoritative-writer invariant + arm-time smoke-check.

---

## 2. Experiment registry (durable, multi-day, multi-session)

The runtime contract between the skill (writer) and the hook (reader) is a registry of active experiments.

### 2.1 Layout
```
~/.claude/hooks/experiments/
├── REGISTRY.json                       (always present once /experiment runs once)
└── <experiment-id>.experiment.json     (one per active experiment)
```

### 2.2 experiment-id rule
`<project-slug>-<YYYY-MM-DD>-<short-hex>` — `project-slug` = lowercase project-root basename, `_`→`-`; `YYYY-MM-DD` = ISO date of creation; `short-hex` = 4-char `secrets.token_hex(2)`. Example: `my-project-2026-01-15-a3f7`.

### 2.3 REGISTRY.json schema
```json
{
  "schema_version": 1,
  "active_experiments": [
    {
      "experiment_id": "<slug>",
      "marker": "<absolute path to experiments/<id>.experiment.json>",
      "experiment_dir": "<absolute path to the experiment dir>",
      "prereg_path": "<absolute path>",
      "phase": "DESIGN | SEALED | RUNNING | ANALYSIS | COMPLETE",
      "started_at": "<ISO-8601 UTC>"
    }
  ]
}
```
The hook treats any unknown / unreadable / malformed registry as an empty active list (fail-open). When the list empties, the file is left at `{"schema_version": 1, "active_experiments": []}` — never deleted — so the hook always sees a deterministic state.

### 2.4 Per-experiment marker schema
`<experiment-id>.experiment.json`:
```json
{
  "schema_version": 1,
  "experiment_id": "<slug>",
  "experiment_dir": "<absolute path>",
  "prereg_path": "<absolute path>",
  "prereg_sealed": false,
  "prereg_sha256": null,
  "prereg_seal_algorithm": "seal_prereg.py: LF-norm bytes 0..^## NN. Seal, rstrip+\\n, SHA-256 UTF-8",
  "frozen_paths": ["<absolute paths: pre-reg, validator.py, analysis code, eval-bank manifest, amendments>"],
  "ledger_path": "<absolute path to <experiment_dir>/EXPERIMENT_LEDGER.md>",
  "section_anchor": "## Frozen-artifact deviation register",
  "phase": "DESIGN",
  "project_root": "<absolute path>",
  "started_at": "<ISO-8601 UTC>",
  "operator": "<name>"
}
```

`prereg_sealed` flips `true` at HASH-FIRST seal (Mode A); that is the instant the freeze-gate begins enforcing for this experiment. `frozen_paths` is the explicit, operator-ratified set of artifacts the methodology depends on; only these are gated (the run's output artifacts are NOT frozen).

### 2.5 Lifecycle
1. **Mode A** writes the marker (`phase: DESIGN`, `prereg_sealed: false`), authors the PRE_REG, then HASH-FIRST seals → flips `prereg_sealed: true`, `phase: SEALED`, registers in REGISTRY.
2. **RUN start** → `phase: RUNNING` (Mode B / skill).
3. **ANALYSIS** → `phase: ANALYSIS` after the run completes and POST_RUN_INTEGRITY lands.
4. **Mode D final seal** → `phase: COMPLETE`, remove the marker AND the registry entry; the gate disarms for that experiment.

### 2.6 Scope-overlap
On Mode A, the skill checks every active experiment for `experiment_dir` / `frozen_paths` overlap with the requested scope and AskUserQuestion-confirms before registering a second experiment that touches shared paths.

---

## 3. Hook protocol (PreToolUse)

Input arrives as JSON on stdin (`tool_name`, `tool_input.file_path`, Read `offset`/`limit`). Exit `0` = allow; exit `2` = block (stderr shown to operator). The hook MUST fail-open on any error. Self-exclusion globs (hardcoded): `**/.claude/**`; the experiment's own `ledger_path`, `decisions.md`, and `*.sha256` sidecars (so the deviation log + seal can always be written).

### 3.1 Freeze + deviation-gate (the core invariant)
For every `Edit / Write / MultiEdit / NotebookEdit`:
1. Load REGISTRY. For each experiment with `prereg_sealed: true`:
   a. If the target is NOT in `frozen_paths` → no opinion (allow; run-output artifacts are free).
   b. If the target IS a frozen artifact → parse the experiment ledger's `## Frozen-artifact deviation register` for the artifact's row.
   c. If that row is **`🔧 deviating`** (an OPEN, logged deviation) → allow (the sanctioned corrigendum edit).
   d. Otherwise (no open deviation since seal) → **BLOCK** (exit 2), naming the experiment-id + the frozen artifact + the Mode C path to log a deviation.
2. First block-vote wins; named in the message.

This is a mark-before-edit bind: the durable ledger row — not the model's memory — authorizes a mutation of frozen methodology, and only after the deviation is narrated in `decisions.md`.

### 3.2 Cold-start resume gate (multi-day; session-scoped, transcript-scan)
For `Bash` (run/build calls) and non-ledger edits under `experiment_dir`, while any experiment is `RUNNING`:
1. Arm = a `RUNNING` experiment in the registry whose run has not been re-grounded in THIS session.
2. Satisfy = a Read covering the PRE_REG **and** the experiment ledger has appeared in the transcript tail since session start.
3. Block (exit 2) the run/build call until those reads land — the model re-observes the frozen state before resuming a long run rather than acting from (lossy) memory.

Cold-start gating is session-scoped (transcript-scan, no state file) so a `RUNNING` experiment from a prior session never over-blocks unrelated work — it re-arms each session and releases on the re-grounding read.

### 3.3 Defensive design
Fires on the 5 tools; ALL exceptions → allow. SIGALRM ceiling (Unix; `hasattr`-guarded). Transcript scan tail-bounded. Pure `_decide(...)` decision core (unit-testable). `--smoke-check` exercises registry parse · frozen-path match · deviation-state detection · cold-start read-coverage · the `_decide` truth table · fail-open. No mode file, no env bypass; the operator brake is a filesystem-direct edit of the hook.

---

## 4. Experiment artifact structure + canonical seal

### 4.1 Artifacts (the on-disk lifecycle; `experiments/<exp>/`)
- **`PRE_REGISTRATION.md`** / `PRE_REG_<name>_<ts>.md` — 16-section template: §1 scope · §2 hypotheses H1..Hn · §4 validator + eval-bank + sampling params · §5 frozen-set / gate discipline · §6 analysis plan + post-hoc policy · §9 thresholds · §11 deviation ledger pointer · §16 (or §NN) Seal. Authored BEFORE results; operator ratifies hypotheses pre-seal.
- **`<exp>.sha256`** — the canonical self-hash sidecar (see §4.2), written atomically.
- **`AMENDMENT_N.md`** — a scope change, co-sealed HASH-FIRST (symmetric fail-soft scope-reduction; never a silent re-scope).
- **`EXPERIMENT_LEDGER.md`** — the machine-readable deviation register the gate reads (`## Frozen-artifact deviation register` table; rows `| artifact | state | reason | logged-at |`, state ∈ `🔒 frozen` / `🔧 deviating` / `✅ resolved`). Paired with the free-form narrative in `decisions.md`.
- **`run_manifest.json` + `manifest.sha256`** — run artifacts + tamper-evidence (atomic writes).
- **`POST_RUN_INTEGRITY.md`** — SHA-256 envelope over all run artifacts.
- **`FINAL_SEAL.md`** — per-run factual seal ledger + verdict pointers (verdicts adjudicated separately, post-seal).

### 4.2 Canonical PRE_REG self-hash algorithm (frozen; do NOT re-derive)
Per `seal_prereg.py` (bundled; authored 2026-04-18 as the corrective action for failure class #1):
1. Read the pre-reg as bytes.
2. Normalize CRLF → LF.
3. Locate the first line-anchored seal header via `re.compile(rb"^## \d+\. Seal", re.M)` — flexible section number (`\d+`), case-sensitive `Seal`, anchored to start-of-line so a *prose* mention of the marker never matches (the marker-collision class that a bare substring `lf.find` hits). Excludes the self-referential seal block.
4. Take prefix bytes `[0 : marker_pos]`.
5. `rstrip()` trailing whitespace, append a single `\n`.
6. SHA-256 over the UTF-8 bytes; lowercase hex.

`python seal_prereg.py <path>` routes to this canonical-prefix algorithm when the seal marker is present (else a naive whole-file hash over the raw bytes) and writes the `.sha256` sidecar atomically — use it; never cite a hash not computed in the current invocation.

The line-anchored regex `^## \d+\. Seal` (re.MULTILINE) is the **single canonical form**: any tool that re-implements the seal must use exactly this marker. It replaced an unsafe substring search (`lf.find(b"## 16. Seal")`) that collided with prose mentions; the change was regression-verified hash-preserving for every pre-registration sealed under the earlier form.

---

## 5. Skill protocol (`/experiment`) — five modes

- **Mode A — design + seal a new experiment.** Confirm scope; resolve project root; scope-overlap check vs REGISTRY; compute experiment-id; scaffold `<experiment_dir>/` + PRE_REGISTRATION (16-section template) + `EXPERIMENT_LEDGER.md`; operator ratifies hypotheses; HASH-FIRST seal (§4.2) → flip `prereg_sealed` + declare `frozen_paths`; write marker + register ACTIVE. Arm-time smoke-check of the ledger parser before relying on the gate.
- **Mode B — resume / cold-start.** Load REGISTRY; pick the experiment; re-read PRE_REG + ledger + latest run-state (satisfies §3.2); continue at the run/analysis point. Promote `phase` to `RUNNING` on run start.
- **Mode C — log a deviation / amendment.** The sanctioned path to touch a frozen artifact: author the `decisions.md` deviation narrative + flip the ledger row to `🔧 deviating` for the named artifact → the gate then allows the corrigendum edit (strikethrough + corrigendum, never silent mutation) → resolve the row to `✅ resolved`. Amendment co-seal sub-flow (author `AMENDMENT_N.md` + HASH-FIRST co-seal) lives here.
- **Mode D — post-run integrity + final seal.** Compute the integrity envelope; author `POST_RUN_INTEGRITY.md` + `FINAL_SEAL.md` + verdict pointers; remove the marker + registry entry (gate disarms).
- **Mode E — status / audit (read-only).** List active experiments + phase + frozen-path freshness. No edits.

Author-only per §6. Hook-gated.

---

## 6. No-agents directive (codified)

**Hard rule.** Experiment design, sealing, running, deviation-logging, and final-sealing are author-only operations. Agent dispatch is forbidden by default (gate the agent-dispatch tool unconditionally if your runtime allows it). Rationale: experiment integrity is the whole point — an agent's unverified claim about a frozen artifact or a hash is the exact failure class this spec exists to prevent. The operator may authorize per-engagement dispatch only via an explicit flag; the spec carries no implicit allowance.

---

## 7. Anti-patterns

- ❌ Citing a hash not computed in the current invocation (failure class #1; propagation across compaction).
- ❌ Editing a frozen artifact post-seal without a logged deviation (the gate blocks; the silent-patch path is the integrity violation).
- ❌ Hand-curating REGISTRY.json or marker files — the skill is the authoritative writer; hand-edits desync the gate.
- ❌ Mutating frozen-at-seal content in place (strikethrough + corrigendum only).
- ❌ Resuming a multi-day run from memory without the cold-start re-read (the gate blocks; saturation is the generator of drift).
- ❌ Stamping a document with a status value outside its own declared frontmatter enum (failure class #4).
- ❌ Bare `## SEAL` markers (line-anchored `## NN. Seal` only; marker-collision class).
- ❌ Dispatching agents for any experiment-class work without the per-engagement opt-in.

---

## 8. Origin + history

- **v1.0** — Authored as the experiment-class member of an enforcement-spec family. Reconstructed the lifecycle from the sealed experiments of a published research series (self-distillation, pruning, a sharded-service measurement, two classifier runs) + `seal_prereg.py`. Implementation files authored in the same arc: `experiment_gate.py` (hook), `experiment.md` (skill). Driving incidents: the five failure classes in §0. Design pattern inherited from proven sibling gates in the author's ecosystem (a phase-open ritual gate, a durable-registry audit gate, and a mark-before-edit write barrier).
- **v1.1** — §4.2 step 3 tightened to the exact canonical regex `^## \d+\. Seal` (re.MULTILINE) + prose-collision rationale; named the single canonical form every re-implementation must share. The marker-collision class (§0 item 3) was documented at v1.0 but the *code* still used the unsafe substring `lf.find(b"## 16. Seal")` — brought into compliance with the documented algorithm; regression-verified hash-preserving for every pre-registration sealed under the earlier form.

---

## 9. Versioning

This spec is **v1.1**. Future revisions: bump the version here; document the change in §8; update downstream files (hook, skill) to match; on a breaking marker/registry change bump `schema_version` and gate hook behavior on the version number with auto-migration where feasible.

---

## 10. Files

- Skill: `experiment.md` (install into your skills dir)
- Hook: `experiment_gate.py` (install into your hooks dir; register as PreToolUse)
- Seal routine: `seal_prereg.py`
- Install + integration patterns: `README.md`
- Registry (created on first Mode A): `~/.claude/hooks/experiments/REGISTRY.json` + `<experiment-id>.experiment.json`
- Settings registration: `~/.claude/settings.json` (`hooks.PreToolUse`)

---

## Footer — pointers

- **Companion files (bundled):** `experiment.md` · `experiment_gate.py` · `seal_prereg.py` · `README.md`
- **Current state command:** `cat ~/.claude/hooks/experiments/REGISTRY.json` (active experiments) · `python ~/.claude/hooks/experiment_gate.py --smoke-check`
- **Spec authority:** self (experiment-class enforcement layer)
- **Core rules:** HASH-FIRST (computed-at-claim) · strikethrough + corrigendum for sealed artifacts
