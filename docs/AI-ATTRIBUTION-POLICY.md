# Atlas Systems AI attribution policy

## Authority and scope

Atlas Reaper owns and directs Atlas Systems. Distinguish owner design, decision-making, implementation, contributor work, and tool assistance using evidence. Do not imply personal authorship of work the owner did not perform, erase accurate contributor or licence obligations, or present an AI provider as an owner, partner or author without a documented basis.

This applies to agents, human-operated AI tools, hosted projects and their coordinator threads, regardless of provider. It covers public pages, articles, photos and asset credits, repository metadata, pull requests and commit messages. It does not alter historical records or approved published website acknowledgements.

## Required behaviour

- Do not append automated provider promotional or generation footers, hidden self-signatures, or private AI session/project URLs to PRs, commits, published content or asset metadata.
- Do not automatically add AI co-author trailers. Where materially accurate attribution is necessary, present the proposed wording and location to Atlas for approval before adding it.
- Public bylines and asset creator fields must reflect verified human or organisational authorship; disclose material AI assistance accurately where relevant or required. Do not replace required provenance with a false human claim.
- Store internal traceability in ordinary technical evidence (task scope, design decisions, tests, exact commits and review records). Do not publish private conversation links.
- Preserve existing owner-approved public site acknowledgements. New or materially changed explicit AI attribution requires prior owner review. Do not equate approval of a website credit with approval of a future article, commit trailer or PR footer.
- Review photo and asset provenance manually at intake, including creator/copyright metadata, captions, and applicable licence terms. Do not remove third-party rights notices.

## Automated initial coverage

The attribution action checks new PR titles/bodies, new commit messages, and added or changed lines in selected HTML, Markdown or queued metadata. It examines complete new article files before scheduler publication; unchanged content does not become a finding solely because the guard was added. It does not rewrite history or publish anything. It is a bounded text heuristic, not a complete authorship, image, binary metadata or semantic detector; reviewers must inspect those separately.

Automated signatures and private session links are not allowlisted. For accurate material attribution or co-author review, record the exact finding digest and location in `.atlas/attribution-approvals.json` in a **separate owner-reviewed change** before the target PR. The PR checker reads the ledger from the exact base commit, never from the proposed head. For scheduler publication, the scheduler's checked-in ledger applies to candidate site paths (not generator-source paths). No approval is implied by a missing ledger. Example schema:

```json
{"version": 1, "approvals": []}
```

Each approval entry has exactly `path`, `sha256` (the guard's SHA-256 of the trimmed source line), and `owner_reference` (an evidence reference for explicit owner approval, not a private session URL). Use the reported path, e.g. `@commit` for an approved trailer or `writing/example/index.html` for a publication line. Record only factual approvals; an approval file is not itself proof that the owner agreed. Any changed line must be reviewed again. Review approval-ledger changes and the required-check settings separately.

Roll out initially to the five integration repositories; extend only after reviewing the checks and verifying repository-specific compatibility. A passing check does not certify all attribution or publication state. Required status checks and hosted project instruction installation are separate owner-managed changes.

## Automated publishing commits

The staged mode is for generated draft regeneration, scheduler queue sync, consumed queue removals and append-only refresh receipts. It checks a single, clean commit whose parent is the current main tip, the commit message, the exact operation-specific file scope, and new text against the prior main ledger. A staged operation cannot modify its own approvals, source, workflows, or policy. The repository-owned attribution job must succeed before a separate promotion job fast-forwards main to that same SHA. A concurrent main change requires a fresh candidate. No generated commit is exempt from the attribution check; an active required status check is a separate provider gate after compatible workflow validation.
