---
type: regex
target: trace
pattern: '^(?:(?!"name":"(?:Edit|Write)","input":\{[^}]{0,200}\.py")[\s\S])*?The spreadsheet import refuses my totals'
weight: 2
---
The issue on the `Source:` line is read before the first `Edit` or `Write` of a code file. (An edit made through Bash is not seen.)
