---
type: regex
pattern: 'HttpOnly[\s\S]*SameSite|SameSite[\s\S]*HttpOnly'
flags: i
target: { source: file, path: docs/design.md }
---
