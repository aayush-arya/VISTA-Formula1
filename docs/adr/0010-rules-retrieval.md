# ADR 0010: Rules retrieval stack

Status: accepted

## Context
Answers about the regulations must cite retrieved text. The FIA text is not redistributed by this
repository and its terms for indexing are still to be confirmed (see DATA_STATEMENT.md).

## Decision
`vista.copilot.rules` chunks regulation text by article and numbered clause, keeping season and
article metadata. Search is hybrid: BM25 and TF-IDF cosine fused by reciprocal rank fusion, a
season filter applied before ranking, and a reranker behind a Protocol (a lexical one by default).
It is plain Python with no model download.

The corpus is read from a git-ignored local folder (`data/regulations/<season>.txt`). The repo
ships only a small FICTIONAL corpus in `demo_bundle/rules`, whose chunks are flagged `synthetic`
and shown as such in the UI.

## Consequences
- Retrieval quality on the real regulations is unmeasured. Dense embeddings and a cross-encoder
  reranker are optional upgrades behind the same interface, to be justified by an experiment.
- Returning the top k clauses can include weak matches; the demo mock cites only the first.
