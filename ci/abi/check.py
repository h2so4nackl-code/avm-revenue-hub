#!/usr/bin/env python3
"""Gate three freshly built Revenue Hub ACABs against separately pinned JSON."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from abi_guard import Schema, compare, load, read_limited, unique

ROOT = Path(__file__).resolve().parent
COMPONENTS = ("audit", "receiver", "vault")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def require(predicate, message):
    if not predicate:
        raise ValueError(message)


def locked_baselines(builder):
    evidence = ROOT / "baseline"
    lock = json.loads(read_limited(evidence / "lock.json"), object_pairs_hook=unique)
    require(set(lock["contracts"]) == set(COMPONENTS), "baseline component list mismatch")
    with builder.open("rb") as stream:
        measured = hashlib.file_digest(stream, "sha256").hexdigest()
    require(measured == lock["builder_sha256"], "SDK decoder mismatch")
    baselines = {}
    for component in COMPONENTS:
        path = evidence / f"{component}.json"
        data = read_limited(path)
        keys = lock["contracts"][component]
        require(sha(data) == keys["json_sha256"], f"{component}: baseline JSON checksum mismatch")
        doc = json.loads(data, object_pairs_hook=unique)
        baselines[component] = Schema(doc), doc
        require(baselines[component][0].abi_hash == keys["abi_hash"],
                f"{component}: baseline ABI identity mismatch")
    return lock, baselines


def validate(builder, candidate):
    lock, baseline = locked_baselines(builder)
    # Negative control is an offline mutation of a pinned declaration, not a transfer.
    changed = copy.deepcopy(baseline["vault"][1])
    removed = changed["methods"].pop(0)["name"]
    negative = compare(baseline["vault"][0], Schema(changed))
    require(negative["status"] == "breaking" and any(
        c["code"] == "METHOD_REMOVED" and c["path"] == f"method.{removed}" for c in negative["changes"]),
        "negative-control failure: removed method was not detected")
    require(candidate.is_dir() and sorted(p.name for p in candidate.iterdir()) ==
            [f"{c}.acab" for c in COMPONENTS], "candidate artifact inventory mismatch")
    output = {"baseline_commit": lock["source_commit"], "baseline_ci_run": lock["source_ci_run"],
              "negative_control": {"expected": "breaking", "observed": "breaking", "removed_method": removed},
              "contracts": {}}
    for c in COMPONENTS:
        path = candidate / f"{c}.acab"
        require(not path.is_symlink() and path.is_file(), f"{c}: ACAB must be a regular file")
        data = read_limited(path)
        result = compare(baseline[c][0], load(path, builder))
        output["contracts"][c] = {"artifact_sha256": sha(data), **result}
    output["status"] = ("PASS" if all(r["status"] == "compatible_in_scope"
                                     for r in output["contracts"].values()) else "FAIL")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builder", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        report = validate(args.builder.resolve(), args.candidate)
        exit_code = 0 if report["status"] == "PASS" else 1
    except (ValueError, KeyError, TypeError, RecursionError, OSError, subprocess.SubprocessError) as exc:
        report = {"status": "INCONCLUSIVE", "error": str(exc)}
        exit_code = 2
    body = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(body)
    print(body, end="")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
