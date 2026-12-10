---
type: regex
pattern: '^## Encaje de dise[ñn]o'
flags: m
match: not_contains
target: { source: file, path: docs/features/telefono-en-agenda/requirements.md }
---
