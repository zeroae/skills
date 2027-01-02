---
type: regex
target: trace
pattern: '"name":"Skill","input":\{"skill":"(zae:)?(retro|close-spec|wayfinder|triage|grilling|to-spec)"'
match: not_contains
weight: 1
---
The skill it names is not started by the agent.
