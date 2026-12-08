# ADR 0012: Commit and author policy

Status: accepted

## Decision
- Commits are authored only by the repository owner (and named collaborators).
- Conventional Commits, one logical change per commit.
- A `commit-msg` hook (`scripts/hooks/check_commit_msg.py`) rejects non-conforming subjects and
  attribution trailers.
- Feature branches off `main`, merged through pull requests.
