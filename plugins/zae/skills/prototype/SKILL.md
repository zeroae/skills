---
name: prototype
description: Build a throwaway prototype to answer a design question. Use when the user wants to sanity-check whether a state model or logic feels right, or explore what a UI should look like.
---

# Prototype

A prototype is **throwaway code that answers a question**. The question decides the shape.

## Pick a branch

Identify which question is being answered, using the user's prompt, the surrounding code, or by asking if the user is around:

- **"Does this logic / state model feel right?"** → read [LOGIC.md](LOGIC.md).
- **"What should this look like?"** → read [UI.md](UI.md).

The two branches produce very different artifacts, so getting this wrong wastes the whole prototype. If the question is genuinely ambiguous and the user isn't reachable, default to whichever branch better matches the surrounding code (a backend module → logic; a page or component → UI) and state the assumption at the top of the prototype.

## Rules that apply to both

1. **Throwaway from day one, and clearly marked as such.** Locate the prototype code close to where it will actually be used (next to the module or page it's prototyping for) so context is obvious, but name it so a casual reader can see it's a prototype, not production. For throwaway UI routes, obey whatever routing convention the project already uses; don't invent a new top-level structure.
2. **Trivial to run.** A UI prototype starts from one command in the project's task runner: `pnpm <name>`, `python <path>`, `bun <path>`, etc. A logic demo is a single HTML file the user double-clicks. Either way, no thinking required to start it.
3. **No persistence by default.** State lives in memory. Persistence is the thing the prototype is _checking_, not something it should depend on. If the question explicitly involves a database, hit a scratch DB or a local file with a clear "PROTOTYPE, wipe me" name.
4. **Skip the polish.** No tests, no error handling beyond what makes the prototype _runnable_, no abstractions. The point is to learn something fast.
5. **Surface the state.** After every action (logic) or on every variant switch (UI), print or render the full relevant state so the user can see what changed.
6. **Capture it when done.** The prototype itself is a **primary source**: it goes on its own branch, out of the main branch. What else happens depends on when it was built:

   - **While planning** (a wayfinder prototype ticket, or a grilling session), nothing is being built yet: fold nothing into the real code. Commit the prototype to `prototype/<ticket number>-<slug>` off the default branch (`prototype/<slug>` when there is no ticket) and push it. Record the **verdict** where the question was asked (the ticket's resolution, or the grilling branch's draft pull request): the question it settled, the answer, the branch, and in prose the **parts to keep**, apart from the scaffolding. For example: "keep the four states and the transitions between them; the in-memory store and the sample data are scaffolding". Under the parts to keep, paste the **approved sample**: what the prototype showed when the user approved it, unchanged. That is the printed output in a code block, one approved run through the states for a logic demo, or, for a page, a screenshot committed on the prototype's branch and linked. Say which of its values are made up. The sample shows what was approved, and the branch shows how it works: when a part to keep changes after the verdict, show it to the user again and replace the sample. The specs and tickets that build on it name the branch and those parts. The branch is deleted when the effort's milestone closes.
   - **While building** (a ticket or spec in progress): fold the validated decision into the real code, then commit the prototype to a throwaway branch and leave a context pointer to that branch on the implementation issue. Capture the verdict too, in the issue or a commit. The main branch keeps only the validated decision.
