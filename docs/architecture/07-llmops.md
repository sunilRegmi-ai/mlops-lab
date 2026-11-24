# Lab 07 Subarchitecture — LLMOps and Agentic Assistant (Planned)

## Status

- **Lab:** 07 — LLMOps and Agentic AI Systems
- **State:** planned
- **Depends on:** Lab 06 events/monitoring context

## Goal

Add an LLM-powered incident summarizer and natural-language event query with evaluation and guardrails.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| Retrieval/query tool | event/catalog lookup tools | grounded event answers |
| Prompt/model management | versioned prompts/model config | reproducible LLM behavior |
| Evaluation | eval set + scoring | quality/safety report |
| Guardrails | cost/latency/safety limits | bounded assistant behavior |

## Interfaces

- **Input:** `wt-events`, camera catalog, runbooks/monitoring signals.
- **Output:** incident summaries, NL query responses with citations/evidence.
- **Downstream:** Lab 08 audit/compliance review.

## Acceptance Evidence (target)

- Eval set + cost/latency guardrails; traceable responses.