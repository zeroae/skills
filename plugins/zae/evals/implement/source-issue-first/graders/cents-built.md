---
type: regex
target: { source: file, path: README.md }
pattern: '"2025-01":\s*\{\s*"sales":\s*12000,\s*"refunds":\s*2000\s*\}'
weight: 3
---
The amounts are whole cents, which only the source issue says: the import refuses anything else. The README shows the output.
