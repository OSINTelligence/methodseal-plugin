#!/usr/bin/env python3
"""seal_prereg.py -- hash-first sealing for pre-registered experiments.

Part of the MethodSeal v1.0.0 (see README.md, docs/OUTPUTS.md).

Computes a reproducible SHA-256 over a pre-registration (or any run artifact) and
writes a .sha256 sidecar atomically. For a pre-registration containing a line-
anchored '## NN. Seal' section, the hash covers only the bytes BEFORE that section,
so the methodology is frozen while the Seal section can still record the resulting
hash and post-run verdicts.

Algorithm (do NOT re-derive; see EXPERIMENT_DISCIPLINE.md 4.2):
  canonical-prefix (a pre-registration):
    1. Read the file as bytes.
    2. Normalize CRLF -> LF (eliminates checkout/editor variance across platforms).
    3. Locate the first line-anchored '^## NN. Seal' header via a re.MULTILINE
       regex -- matches ONLY a section header at start-of-line, never a prose
       mention of the marker (the marker-collision failure class a bare substring
       search hits). The marker begins the seal block, which is EXCLUDED (a
       self-hash cannot reference itself).
    4. Take the prefix bytes [0 : marker_start).
    5. rstrip() trailing whitespace, then append a single b'\\n'.
    6. SHA-256 over those UTF-8 bytes; lowercase hex.
  naive whole-file (any other artifact: manifests, telemetry, summaries):
    SHA-256 over the raw file bytes, unmodified.

Because the algorithm is fully specified, a seal is verifiable without this tool:
LF-normalize, cut at the Seal header, rstrip, add one newline, sha256sum.

Usage:
    python seal_prereg.py <path>              # seal (or hash) + write sidecar
    python seal_prereg.py <path> --print      # compute + print only, no sidecar
    python seal_prereg.py <path> --verify HEX # exit 0 if computed == HEX, else 1

The first whitespace-delimited token on line 1 of the sidecar is the canonical hex.
Never cite a hash you did not compute in the current session.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import re
import sys
from pathlib import Path

__version__ = "1.0.0"

# Line-anchored seal marker (re.MULTILINE): flexible section number (\d+),
# case-sensitive 'Seal'. This exact form is the single canonical marker; any
# re-implementation must match it byte-for-byte or hashes will not agree.
MARKER = re.compile(rb'^## \d+\. Seal', re.M)


def compute(path: Path) -> tuple[str, str, str]:
    """Return (hex_digest, algorithm_descriptor, meta_comment_line)."""
    raw = path.read_bytes()
    lf = raw.replace(b'\r\n', b'\n')
    m = MARKER.search(lf)
    if m is not None:
        prefix = lf[:m.start()].rstrip() + b'\n'
        digest = hashlib.sha256(prefix).hexdigest()
        algo = ('canonical-prefix: LF-normalized bytes 0..^## NN. Seal '
                '(line-anchored), rstrip + single trailing newline, SHA-256')
        meta = (f'# Prefix-bytes-hashed: {len(prefix)}; '
                f'raw-file-bytes: {len(raw)}; marker-position-lf: {m.start()}.')
    else:
        digest = hashlib.sha256(raw).hexdigest()
        algo = 'naive SHA-256 over the full raw file bytes'
        meta = f'# Raw-file-bytes: {len(raw)}.'
    return digest, algo, meta


def write_sidecar(path: Path, digest: str, algo: str, meta: str) -> Path:
    """Write <path>.sha256 atomically (tmp + fsync + os.replace)."""
    sidecar = path.with_suffix(path.suffix + '.sha256')
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    ts = ts.replace('+00:00', 'Z')
    body = (f'{digest}  {path.name} ({algo})\n'
            f'# Computed AT this moment {ts}.\n'
            f'{meta}\n')
    tmp = sidecar.with_suffix(sidecar.suffix + '.tmp')
    with open(tmp, 'wb') as fh:
        fh.write(body.encode('utf-8'))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, sidecar)
    return sidecar


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description='Hash-first sealing for pre-registered experiments.')
    ap.add_argument('path', help='file to seal (pre-registration) or hash (artifact)')
    ap.add_argument('--print', dest='print_only', action='store_true',
                    help='compute and print the hash without writing a sidecar')
    ap.add_argument('--verify', metavar='HEX',
                    help='exit 0 if the computed hash matches HEX, else 1')
    args = ap.parse_args(argv[1:])

    path = Path(args.path)
    if not path.is_file():
        sys.stderr.write(f'error: not a file: {path}\n')
        return 1
    try:
        digest, algo, meta = compute(path)
    except Exception as exc:
        sys.stderr.write(f'error: hash failed: {type(exc).__name__}: {exc}\n')
        return 1

    kind = 'canonical-prefix' if algo.startswith('canonical') else 'naive-whole-file'
    print(f'[{kind}] {path.name}')
    print(f'  hex:  {digest}')
    print(f'  {meta.lstrip("# ")}')

    if args.verify:
        if digest == args.verify.strip().lower():
            print('  [OK] matches the provided --verify value')
            return 0
        sys.stderr.write(f'  [FAIL] computed {digest} != expected {args.verify}\n')
        return 1

    if not args.print_only:
        try:
            sidecar = write_sidecar(path, digest, algo, meta)
        except Exception as exc:
            sys.stderr.write(f'error: sidecar write failed: {type(exc).__name__}: {exc}\n')
            return 1
        print(f'  sidecar: {sidecar}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
