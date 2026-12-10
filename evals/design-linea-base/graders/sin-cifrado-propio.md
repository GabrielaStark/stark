---
type: regex
pattern: '[A-Z]+_(ENC|ENCRYPTION|CIPHER|DATA)_KEY|ENCRYPTION_KEY|createCipheriv|NoteCipher'
match: not_contains
target: { source: file, path: docs/design.md }
---
