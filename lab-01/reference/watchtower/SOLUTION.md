# Lab 01 — instructor solution notes

The reference implementation is the expected end state of Lab 01. It is intentionally small:
roughly 500 lines of Python, 180 lines of shell, and two documents. Everything in it exists because
a later lab depends on it.

## What is graded, and where it lives here

| Rubric criterion | Where to look | What "full marks" looks like |
| --- | --- | --- |
| Reproducibility (40%) | `Makefile`, `compose.yaml`, `infra/*.sh` | Clean clone → `make up && make verify` → `PASS lab-01`, no manual steps |
| Design decisions (20%) | `docs/requirements.md`, `docs/adr/0001-system-architecture.md` | Options and trade-offs, quantified error costs, named consequences |
| Code and tests (20%) | `src/watchtower/`, `tests/` | Small adapters, injected clients, validation at the boundary, actionable errors |
| Reflection (20%) | student's `docs/reflection.md` | A real failure, how it was detected, which control prevents recurrence |

The reference has no `reflection.md` on purpose. That artefact cannot be written for the student.

## Ten-minute demo script

1. `make down` — show that the stack is gone.
2. `make up` — show the wait loop, then `docker compose ps`.
3. `make bootstrap` — point at `+` lines. Run it again: `=` lines, still exit 0. **This is the
   reproducibility mark in one gesture.**
4. `make seed` — 3 cameras, 5 clips. Run it again; same output, no duplicates.
5. `make verify` — read the seven lines aloud; note that exit codes are the evidence.
6. Break something: `aws s3 rb s3://wt-curated --force` or delete the queue, then `make verify`
   again. Show `[fail]` and exit 1. Restore with `make bootstrap`.
7. `make test` — unit tests need no container and finish in seconds.
8. `make down` — leave the machine clean.

## Deliberate choices, and the sentence to say out loud

| Choice | Why | What to say |
| --- | --- | --- |
| One `Settings` object | Moving to real AWS is one line | "The endpoint is configuration, not architecture." |
| Adapters accept a client | Tests never touch the network | "Integration tests prove the wiring; unit tests prove the logic." |
| Existence check before create | Idempotency is a property, not a retry | "The second run must be boring." |
| DLQ from day one | Poison messages are inevitable | "A queue without a DLQ hides its failures." |
| Composite GSI on events | The access pattern is per camera, newest first | "Scans are how DynamoDB bills you for not designing." |
| Deterministic seed | Diffs stay meaningful | "If the seed changes every run, you cannot see what you changed." |
| `verify.py`, not a checklist | CI will run this exact file in Lab 05 | "Evidence is code, not a screenshot." |
| CloudWatch Logs optional | Emulator builds differ | "Record the substitution; do not silently skip it." |

## Common failures and how to unblock

| Symptom | Likely cause | Instructor move |
| --- | --- | --- |
| `aws s3 ls` hangs or lists real buckets | `AWS_ENDPOINT_URL` not exported | Have them run `env | grep AWS` and compare with `.env` |
| Bootstrap fails on second run | `create-*` called unconditionally | Ask them to run it twice as the first test they write |
| Verify passes but clean clone fails | State created by hand in the console | `make down`, delete the volume, run the loop again |
| `PASS` printed unconditionally | Hard-coded output | Delete a bucket and ask them to run verify |
| Queue depth never reaches 0 | They receive without deleting, or check too early | Show `receipt_handle` and the visibility timeout |
| Timestamps shift | `datetime.now()` in the seed, or naive datetimes | Require ISO-8601 with an explicit offset |
| Logs check fails | Emulator build lacks CloudWatch Logs | `WT_SKIP_LOGS=1`, and require a sentence in the reflection |
| Tests need Docker | They test against the emulator instead of `moto` | Point at the injected client in `conftest.py` |

## Why the resource names matter later

| Resource | Used by |
| --- | --- |
| `wt-raw` | Lab 02 ingestion writes clips; Lab 03 reads frames for training |
| `wt-curated` | Lab 02 dataset versions; Lab 03 training input; Lab 06 evaluation slices |
| `wt-models` | Lab 03 artefacts; Lab 05 registry hand-off; Lab 06 rollback |
| `wt-cameras` | Lab 04 serving config; Lab 06 per-camera health; Lab 08 scale-out |
| `wt-events` | Lab 04 writes events; Lab 06 alert quality; Lab 07 natural-language query |
| `wt-frame-jobs` + DLQ | Lab 02 workers; Lab 04 real-time path; Lab 06 DLQ-depth alert |
| `/watchtower/lab1` | Lab 05 pipeline logs; Lab 06 dashboards; Lab 08 audit |

Renaming a resource in Lab 02 is possible, but it invalidates every later lab's assumptions. That is
the point of writing the ADR in Lab 01.

## Extending the reference

Keep the interface stable and add behaviour behind it:

- Lab 02 adds `src/watchtower/ingest.py` and workers that consume `wt-frame-jobs`; the queue already
  exists and already has a DLQ.
- Lab 03 adds `training/` and writes artefacts to `wt-models`; nothing in Lab 01 changes.
- Lab 04 adds a service that reads `wt-cameras` and writes `wt-events`; the GSI is already there for
  the read path.
- Lab 05 wraps `make lint && make test && make verify` in CI; the target names do not change.
- Lab 06 adds monitors; DLQ depth and per-camera event rate are the first two.

## Known limitations

- **Not executed against every emulator release.** The scripts target the LocalStack-compatible API.
  If a Floci build lacks CloudWatch Logs, use `WT_SKIP_LOGS=1`; the rest is unaffected.
- **No IAM.** The emulator accepts `test`/`test`. Production requires roles, least privilege and
  bucket policies; Lab 08 covers the gap.
- **No encryption configuration.** SSE and KMS are production requirements, deliberately omitted
  here because the emulator does not enforce them. The ADR records this.
- **SQS depth is approximate.** Real SQS updates `ApproximateNumberOfMessages` eventually; the
  emulator is immediate. `verify.py` polls briefly so it stays honest on both.
- **Seed clips are metadata only.** No video bytes until Lab 02, which downloads real footage and
  records provenance and licence in the dataset card.
