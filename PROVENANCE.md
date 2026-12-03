# Provenance

This plugin is a packaging of the sealed **MethodSeal v1.0.0** release
([repository](https://github.com/OSINTelligence/MethodSeal), [DOI 10.17605/OSF.IO/H64GM](https://doi.org/10.17605/OSF.IO/H64GM)).
The release's integrity manifest, `SHA256SUMS`, has the published SHA-256
`a371bdab9155c63131e2c906374fce0533e28b0c7bb3837d14e1f7837b69adff`.

## Files carried over unchanged

Each of these files is byte-identical to the file of the same content in the
v1.0.0 release. The hash in the third column is the one listed in the
release's `SHA256SUMS`, and CI re-checks it on every push.

| file in this plugin | file in MethodSeal v1.0.0 | SHA-256 | status |
|---|---|---|---|
| `experiment_gate.py` | `experiment_gate.py` | `c66b92fa7b2d181705f6f8851ba1f27c9e77c570ff21a1fbe4b712a192ef70ab` | byte-identical |
| `seal_prereg.py` | `seal_prereg.py` | `28cacc13234896edd4bc6284810ef28cca0245b0696208edd90ca6bfef71c71c` | byte-identical |
| `skills/experiment/EXPERIMENT_DISCIPLINE.md` | `EXPERIMENT_DISCIPLINE.md` | `138f0e872320bcde1c670f47fb4c7808fec0655256811b71e15d6235e9564074` | byte-identical |
| `LICENSE` | `LICENSE` | `626c952565940a697a1b138174b0bc9ad531a5229c80d88557d195a928267a76` | byte-identical |

To check by hand, compare `sha256sum` of each file here with the matching line
of [`SHA256SUMS`](https://github.com/OSINTelligence/MethodSeal/blob/v1.0.0/SHA256SUMS)
in the release.

## The one adapted file

`skills/experiment/SKILL.md` is derived from the release's `experiment.md`.
Its current SHA-256 is `a4f699e496b922458a126d8534c150f997e53b4cb6d6bc7e9065c10c45f38e36`. Every change is about installing as a
plugin; no rule, gate, mode or step changes:

- Paths to the sealing routine, the hook and the spec point inside the plugin
  through `${CLAUDE_PLUGIN_ROOT}`, which Claude Code fills in when it loads the
  skill. The manual install expected them in `~/.claude/hooks/`.
- Commands carry the plugin prefix: `/experiment` becomes `/methodseal:experiment`.
- The docs links point at the release's documentation on GitHub, since the plugin
  does not bundle the `docs/` folder.
- The `description` value in the front matter is wrapped in single quotes so it
  parses as strict YAML. The text itself is unchanged.

The experiment state locations, `~/.claude/hooks/experiments/REGISTRY.json` and
the per-experiment markers, are unchanged, because the hook reads them from
there wherever it is installed.

### Full diff

```diff
--- MethodSeal v1.0.0: experiment.md
+++ methodseal-plugin: skills/experiment/SKILL.md
@@ -3 +3 @@
-description: Hashed/sealed experiment workflow framework. Auto-invoke when the operator asks to — "start an experiment", "pre-register", "design an experiment", "seal the pre-reg", "run the eval/ablation", "log a deviation", "amend the experiment", "post-run integrity", "final seal the run", "resume the experiment", or describes a multi-day experiment (eval / ablation / training run / any empirical study) that must stay scientifically frozen. Drives five modes (A design+seal / B resume+cold-start / C deviation+amendment / D post-run-integrity+final-seal / E status), supports concurrent experiments via REGISTRY.json, HASH-FIRST seals the pre-registration, declares frozen_paths, and arms experiment_gate.py for hard freeze + cold-start enforcement. Author-only: experiment-class work is not delegated to sub-agents (an agent's unverified claim about a sealed hash is the exact failure this prevents).
+description: 'Hashed/sealed experiment workflow framework. Auto-invoke when the operator asks to — "start an experiment", "pre-register", "design an experiment", "seal the pre-reg", "run the eval/ablation", "log a deviation", "amend the experiment", "post-run integrity", "final seal the run", "resume the experiment", or describes a multi-day experiment (eval / ablation / training run / any empirical study) that must stay scientifically frozen. Drives five modes (A design+seal / B resume+cold-start / C deviation+amendment / D post-run-integrity+final-seal / E status), supports concurrent experiments via REGISTRY.json, HASH-FIRST seals the pre-registration, declares frozen_paths, and arms experiment_gate.py for hard freeze + cold-start enforcement. Author-only: experiment-class work is not delegated to sub-agents (an agent''s unverified claim about a sealed hash is the exact failure this prevents).'
@@ -7,4 +7,4 @@
-# /experiment — hashed/sealed experiment workflow
-
-**Package:** MethodSeal v1.0.0 · **Spec:** `EXPERIMENT_DISCIPLINE.md`
-v1.1 · **Docs:** `docs/USAGE.md` (lifecycle), `docs/OUTPUTS.md` (every artifact + field).
+# /methodseal:experiment — hashed/sealed experiment workflow
+
+**Package:** MethodSeal v1.0.0, Claude Code plugin packaging · **Spec:** `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md`
+v1.1 · **Docs:** [USAGE](https://github.com/OSINTelligence/MethodSeal/blob/v1.0.0/docs/USAGE.md) (lifecycle), [OUTPUTS](https://github.com/OSINTelligence/MethodSeal/blob/v1.0.0/docs/OUTPUTS.md) (every artifact + field).
@@ -22 +22 @@
-This skill implements `EXPERIMENT_DISCIPLINE.md` (bundled) v1.1. **When skill body
+This skill implements `EXPERIMENT_DISCIPLINE.md` (bundled at `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md`) v1.1. **When skill body
@@ -36,2 +36,2 @@
-3. **Enforcement (hook)** — `experiment_gate.py` (PreToolUse, installed in your
-   hooks dir). Reads the registry on every gated event; **freeze + deviation-gate**
+3. **Enforcement (hook)** — `${CLAUDE_PLUGIN_ROOT}/experiment_gate.py` (PreToolUse, registered
+   automatically by this plugin's `hooks/hooks.json`). Reads the registry on every gated event; **freeze + deviation-gate**
@@ -73 +73 @@
-/experiment <experiment-name>
+/methodseal:experiment <experiment-name>
@@ -112 +112 @@
-6. **HASH-FIRST seal the pre-reg.** Run `python seal_prereg.py <prereg_path>`
+6. **HASH-FIRST seal the pre-reg.** Run `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <prereg_path>`
@@ -147 +147 @@
-   python -X utf8 -c "import sys,pathlib; sys.path.insert(0,str(pathlib.Path.home()/'.claude'/'hooks')); from experiment_gate import _ledger_artifact_state; t=open(r'<abs EXPERIMENT_LEDGER.md>',encoding='utf-8').read(); rows=[l for l in t.splitlines() if l.strip().startswith('|') and '`' in l]; assert rows, 'no parseable rows'; print('LEDGER_PARSER_SMOKE PASS:',len(rows),'rows')"
+   python -X utf8 -c "import sys,pathlib; sys.path.insert(0,r'${CLAUDE_PLUGIN_ROOT}'); from experiment_gate import _ledger_artifact_state; t=open(r'<abs EXPERIMENT_LEDGER.md>',encoding='utf-8').read(); rows=[l for l in t.splitlines() if l.strip().startswith('|') and '`' in l]; assert rows, 'no parseable rows'; print('LEDGER_PARSER_SMOKE PASS:',len(rows),'rows')"
@@ -156 +156 @@
-/experiment --resume <experiment-id>     # or no-arg auto-detect from REGISTRY
+/methodseal:experiment --resume <experiment-id>     # or no-arg auto-detect from REGISTRY
@@ -170 +170 @@
-/experiment --deviate <experiment-id>     # or --amend
+/methodseal:experiment --deviate <experiment-id>     # or --amend
@@ -184 +184 @@
-   HASH-FIRST via `python seal_prereg.py <amendment>`; add it to `frozen_paths`
+   HASH-FIRST via `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <amendment>`; add it to `frozen_paths`
@@ -190,4 +190,4 @@
-/experiment --finalseal <experiment-id>
-```
-
-1. **Compute the integrity envelope** — `python seal_prereg.py <each run artifact>`
+/methodseal:experiment --finalseal <experiment-id>
+```
+
+1. **Compute the integrity envelope** — `python "${CLAUDE_PLUGIN_ROOT}/seal_prereg.py" <each run artifact>`
@@ -210 +210 @@
-/experiment --status
+/methodseal:experiment --status
@@ -243,4 +243,4 @@
-- `EXPERIMENT_DISCIPLINE.md` — the spec (why each gate exists; authority on conflict).
-- `experiment_gate.py` — the enforcement hook; install to your hooks dir
-  (`~/.claude/hooks/` for Claude Code) and register it as a PreToolUse hook.
-- `seal_prereg.py` — the sealing routine (bundled).
+- `${CLAUDE_PLUGIN_ROOT}/skills/experiment/EXPERIMENT_DISCIPLINE.md` — the spec (why each gate exists; authority on conflict).
+- `${CLAUDE_PLUGIN_ROOT}/experiment_gate.py` — the enforcement hook; this plugin registers it as a
+  PreToolUse hook through `hooks/hooks.json`, so there is nothing to install by hand.
+- `${CLAUDE_PLUGIN_ROOT}/seal_prereg.py` — the sealing routine (bundled).
```

## Files added for the plugin

`.claude-plugin/plugin.json` (manifest), `.claude-plugin/marketplace.json` (lets this
repository serve as its own one-plugin marketplace), `hooks/hooks.json` (registers the gate),
`assets/icon.png` (listing icon, cropped from the MethodSeal featured image),
`README.md`, this file, and the CI under `.github/`, including an end-to-end test
that runs the exact hook command against a sealed experiment on disk.
