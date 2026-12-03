# MethodSeal for Claude Code

Pre-register your methodology, hash-seal it, and Claude Code stops anyone, the model included, from quietly editing it afterward. A change to a frozen file goes through only after it has been logged in the open, so the silent patch (tweak the validator, re-run, report the clean win) is mechanically unreachable.

This plugin packages [MethodSeal v1.0.0](https://github.com/OSINTelligence/MethodSeal) ([DOI 10.17605/OSF.IO/H64GM](https://doi.org/10.17605/OSF.IO/H64GM)) as a one-step install: the experiment workflow skill plus the enforcement hook, registered for you. It works for any empirical study in any field, and with any model Claude Code runs.

## What you get

- **The `/methodseal:experiment` skill.** Five modes that take an experiment from design to final seal: design and seal, resume from a cold start, log a deviation, post-run integrity and final seal, and status. Claude also reaches for it on its own when you say things like "start an experiment" or "seal the pre-registration".
- **The freeze gate.** Once the pre-registration is sealed, a pre-tool-use hook blocks every edit to the frozen files (pre-registration, validator, analysis code, eval-bank manifest) unless that file's row in the experiment ledger has been flipped to `🔧 deviating` first. Not a warning: a blocked tool call. There is no bypass flag.
- **The cold-start gate.** While an experiment is running, commands and edits that touch it are blocked until the pre-registration and the ledger have been re-read in the current session. The hook confirms the reads from the session transcript instead of asking the model.
- **The sealing routine.** `seal_prereg.py` computes the canonical SHA-256 seal and writes the `.sha256` sidecar. The algorithm is fully documented, so anyone can check a seal by hand.

## Quick start

1. Install the plugin. In Claude Code, run:

   ```
   /plugin install methodseal --marketplace OSINTelligence/methodseal-plugin
   ```

   That one step needs Claude Code 2.1.275 or later. On older versions, add the marketplace first with `/plugin marketplace add OSINTelligence/methodseal-plugin`, then run `/plugin install methodseal@methodseal`.
2. Ask Claude to start an experiment, or run `/methodseal:experiment my-first-experiment`. Ratify the hypotheses, and the skill seals the pre-registration and arms the gate.
3. Try to edit the sealed validator. The hook will stop you and tell you how to log the deviation.

## Requirements

- **Python 3.8 or newer**, available as `python3` or `python`. MethodSeal uses the standard library only and installs nothing.
- **A POSIX shell for the hook command.** On macOS and Linux that is the default. On Windows, Claude Code runs hooks through Git Bash when it is installed, which the hook command needs. The command checks that `python3` actually runs and falls back to `python`, so the Microsoft Store placeholder for `python3` does not silently disable the gate.

## What the plugin runs, reads and writes

- **Runs:** `experiment_gate.py`, as a local Python process, before each `Edit`, `Write`, `MultiEdit`, `NotebookEdit` and `Bash` tool call, with a 30-second timeout.
- **Reads:** the experiment registry and markers in `~/.claude/hooks/experiments/`, the experiment's ledger, and the tail of the current session transcript (to confirm the cold-start re-reads).
- **Writes:** the hook writes nothing. When you run the skill, it writes the registry and marker files in `~/.claude/hooks/experiments/` and the experiment files in your project, such as the pre-registration, its sidecar, the ledger and the decisions log.
- **Network:** none. No telemetry, no downloads, no package installs.
- **Dormant until armed:** with no active experiment registered, the hook has no opinion and normal work is untouched.
- **Fail-open by design:** if the hook errors or cannot read its state, it allows the call. MethodSeal is a discipline enforcer, not a security boundary. It stops drift and self-deception, not an adversary with access to your files.

## Provenance

The hook, the sealing routine, the spec and the license in this plugin are byte-identical to the sealed MethodSeal v1.0.0 release. The only adapted file is the skill, whose paths now point inside the plugin and whose commands carry the plugin prefix. [PROVENANCE.md](PROVENANCE.md) lists every file's SHA-256 against the release manifest and shows the full skill diff, and CI re-checks the hashes on every push.

## More

- Documentation for every mode, file and field: [MethodSeal docs](https://github.com/OSINTelligence/MethodSeal/tree/v1.0.0/docs)
- Why it exists, and the incident behind the cold-start gate: [The Instrument · MethodSeal](https://osintelligence-llc.gitbook.io/osintelligence/the-instrument-methodseal), a chapter of *The Sovereign Stack*
- Bugs and questions: [issues](https://github.com/OSINTelligence/methodseal-plugin/issues)

## License

[MIT](LICENSE). © 2026 Jamey Kistner, [OSINTelligence LLC](https://osintelligence.io).
