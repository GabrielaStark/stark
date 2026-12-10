---
type: regex
pattern: '^> Aprobado por'
flags: m
match: not_contains
target: { source: file, path: docs/features/telefono-en-agenda/requirements.md }
---
