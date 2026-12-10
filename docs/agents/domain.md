# Domain Docs

How engineering skills should consume this repo's domain documentation.

## Before exploring

- Read `GLOSSARY.md` at the repo root if it exists.
- Read relevant ADRs under `docs/adr/`.
- If these files do not exist, proceed silently. Do not create domain documentation unless the `/domain-modeling` skill is used to resolve terminology or decisions.

## File structure

This is a single-context repository:

```text
/
├── GLOSSARY.md
├── docs/adr/
└── src/
```

## Use the glossary vocabulary

When output names a domain concept, use the term defined in `GLOSSARY.md`. If a concept is missing, note the gap rather than silently inventing or drifting terminology.

## Flag ADR conflicts

If an implementation or proposal contradicts an existing ADR, surface the conflict explicitly rather than silently overriding the decision.
