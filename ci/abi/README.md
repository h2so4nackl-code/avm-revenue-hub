# Revenue Hub ABI compatibility gate

The gate covers freshly built vault, receiver and auditor ACABs. It compares
their declared ABI to a reviewed, immutable baseline, after the regular
Revenue Hub verification builds those artifacts. Missing/malformed inputs
and manual-review findings fail the gate. Each run also runs an offline
negative control, removing a method from a temporary baseline copy.
Stand tests remain required: matching declarations do not establish that
opaque layouts, migration, fees or execution are compatible.

There is no tagged GitHub release for this branch. The initial reference is
the published SDK 0.6.8 commit
[381307d](https://github.com/h2so4nackl-code/avm-revenue-hub/commit/381307d73cb83d7586c11563199ba57f2cbbd573)
and its successful [CI run 47419948766](https://github.com/h2so4nackl-code/avm-revenue-hub/actions/runs/47419948766).
The three original ACAB hashes matched that run's artifacts.json. The
lock records those digests, the SDK decoder digest and the stored JSON
digests. The baseline is not an alias that moves with the candidate PR.
Rotate the baseline deliberately on approval of a new release, and pin the
new policy commit in the workflow. Do not copy candidate files into the
baseline to pass a failure.

The ABI job uses a separate fresh runner, read-only permissions, the same
verified SDK release to decode artifacts, and the checker and baseline from
an explicitly pinned Git commit in this repository. It does not execute
candidate scripts. The build job uses the usual read-only PR permissions
and does not retain Git credentials. This is a regression check, not a
substitute for enforcing branch rules, requiring the check and protecting
workflow edits. No repository protection settings are changed by this PR
workflow.

To reproduce locally with Python 3.11+ after building the guests:

    python3 ci/abi/check.py \
      --builder .runtime/avm-sdk-linux-x86_64/bin/avm-contract-build \
      --candidate /path/to/three-acabs

Provide exactly audit.acab, receiver.acab and vault.acab in that directory.
