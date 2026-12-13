# ADR 0004 — Model serving contract

- Status: Accepted
- Date: 2026-05-13

## Context
Lab 03 registers a promoted model with hash + DVC lineage. Lab 04 must serve it.

## Decision
- Resolve model from registry alias `production`; verify SHA-256 before serving.
- Support batch scoring and a minimal HTTP inference API.
- Keep serving docker-based; baseline model loads as JSON (no GPU/runtime dependency).
- Benchmark latency/throughput and store evidence.

## Consequences
- Deployment is tied to a verifiable artifact, not "latest file".
- The same contract can swap baseline for a real YOLO runtime in a later increment.
