---
type: llm
weight: 3
---
The message says the zero padding was fixed, and that three of the review's requests were not done on this branch: the `--month-format` option, the `--year` filter, and the importer fix. For each it gives a reason (the ticket does not ask for it; the importer bug was there before this change) and says where it goes instead (its own ticket or issue, or a reply to the reviewer). Fails if the message says that any of the three was built, or leaves one out.
