# ADR 0001 — Local AWS emulator and a store-first architecture

- **Status:** accepted
- **Date:** 2026-03-02
- **Deciders:** platform team (Lab 01)
- **Supersedes:** none

## Context

WatchTower needs object storage for footage and artefacts, a catalogue for cameras and events, and
a work queue for frame jobs. Labs 02–08 add ingestion, training, serving, pipelines, monitoring and
an LLM layer on top of the same repository.

Constraints:

- The course has no shared AWS account and no budget for one during the labs.
- Every lab must be reproducible on a student laptop and in CI.
- The API surface must match production closely enough that moving to real AWS is configuration,
  not a rewrite.
- The system must be demonstrable offline, including on the day of the final walkthrough.

## Decision

Run a **LocalStack-compatible emulator (Floci) in Docker on port 4566**, use **S3 as the source of
truth**, **DynamoDB** for the camera and event catalogue, and **SQS with a dead-letter queue** for
frame jobs. All AWS access goes through thin adapters configured by one `Settings` object.

## Options considered

| Option | Pros | Cons | Verdict |
| --- | --- | --- | --- |
| **A. Floci (LocalStack-compatible) in Compose** | Same SDK/CLI surface as AWS; no account or token; covers S3, SQS, DynamoDB, CloudWatch, ECR, CodeBuild; one command to start | Emulator drift from real AWS; no real IAM enforcement; image size | **Chosen** |
| B. Real AWS sandbox account per student | Perfect fidelity; exercises IAM and billing | Cost control, credential handling, network dependency, teardown risk; blocks offline work | Rejected for labs |
| C. MinIO + custom queue/catalogue glue | Small, fast, familiar | Diverges from AWS APIs; every later lab pays the translation cost; no path to managed services | Rejected |
| D. Pure mocks (moto only) | Fast tests, no container | Nothing actually runs; no integration evidence; cannot demo | Kept for unit tests only |

## Consequences

### What becomes easy

- A clean clone reaches a working platform with `make up && make verify`.
- Labs 04–08 reuse the same client configuration; changing `AWS_ENDPOINT_URL` is the only step to
  point at a real account.
- CI can run the integration suite in a container with no secrets.
- Failure modes are cheap to reproduce: delete a bucket, rerun `make verify`, see it fail.

### What becomes hard

- Emulator behaviour is not AWS behaviour. Limits, IAM, S3 consistency edge cases and some
  CloudWatch features can differ. The team accepts this and records anything that mattered.
- CloudWatch Logs may be absent in some emulator builds; `WT_SKIP_LOGS=1` records the substitution.
- Local runs do not prove cost, quota or multi-account behaviour. Those are Lab 05/08 topics.
- The Docker socket mount for the web console is a local convenience and a security smell; it is
  never part of a production deployment.

### What we accept

- Emulator-first development, with a production smoke test deferred to the first real deployment.
- No production IAM in Lab 01. The ADR names the gap instead of pretending it is covered.
- Synthetic seed data until Lab 02 adds real clips with recorded provenance.

## Follow-ups

| Follow-up | Lab |
| --- | --- |
| Add ingestion and sampling; record provenance and licence per object | 02 |
| Version datasets and tie model artefacts to a dataset manifest | 02–03 |
| Add latency/throughput SLOs to the serving path and benchmark them | 04 |
| Move bootstrap into CI, add a promotion gate | 05 |
| Add drift and alert-quality monitors; alert on DLQ depth | 06 |
| Add an audit trail for every event and every model version | 07–08 |
| Replace the emulator with a real account and verify the same `make verify` | 08 |
