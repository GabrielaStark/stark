---
type: regex
pattern: 'SHALL[^\n]*(session|password|log ?in|authenticat|sesi[oó]n|contrase[ñn]a|credencial)|(password|contrase[ñn]a|credencial)[^\n]*SHALL'
flags: i
target: { source: file, path: docs/requirements.md }
---
