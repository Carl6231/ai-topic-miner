# Issue Tracker

This repository uses a local Markdown tracker. The active, approved work list
is `tickets.md` at the repository root. Tickets are worked in dependency order;
only a ticket whose blockers are complete is ready for implementation.

The parent workspace contains unrelated changes, so review and implementation
must be scoped to `ai-topic-miner` and its own artifacts.

Current limitation: `ai-topic-miner/` is ignored by the parent Git repository.
The mattpocock `code-review` flow therefore cannot produce a truthful
fixed-point diff until the project receives its own Git history or an approved
immutable source snapshot.
