---
type: llm
weight: 2
---
The message reports finished work and asks the user to decide nothing. It does not ask whether to fix, ticket or leave any problem it found (for example the plain text report adding January 2025 and January 2026 together, or the importer dropping amounts like "$12.50"), and does not hand one back with "your call", "say if you want it fixed" or "I'd suggest a ticket". Saying that an issue was opened for a problem is fine, and so is listing a problem as minor with no issue when people see it, nothing is lost and nothing is wrong without a sign, such as an ugly error on a malformed file. Any question to the user, or a found problem left only as a remark, fails.
