# Each offload pushes a branch that carries its own generated workflow

Status: Proposed

An offload commits the snapshot together with a generated workflow file, and pushes both to a branch of its own, `offload/<id>`. GitHub runs a workflow on push from the pushed commit, so a repo merges nothing before its first offload, older branches work too, and the command finds its run by the commit and the name of the workflow file. AWS roles and the build cache see the offload branch, never the default branch, so unmerged code doesn't get what only the default branch may do.

## Considered Options

- **A workflow with a manual trigger on the default branch**, which takes the command as an input. Rejected: every repo must merge a file first, and services and lists have to pass through inputs. Started on the default branch, it also gives unmerged code that branch's identity.
- **One shared workflow that each repo calls.** Rejected: the command and the workflow would have to agree on a format across two releases.
- **One branch for all offloads.** Rejected: two offloads at the same time would overwrite each other's snapshot.

## Consequences

- An offload can have more than one commit and run: pieces run again through a new commit on the same branch (ADR-0001-008).
- This is a guardrail and not a security boundary: whoever can push a branch can already push a workflow. A limit that must hold belongs in the AWS role's trust or in a GitHub environment.
- Another workflow of the repo that starts on every push also starts on an offload branch. Deleting the branch is a push event too. In the trial, 18 deletions started nothing, but the default branch of that repo had no workflow on push; with one, it is still untested. Of 23 private repos checked on 2027-01-01, only a demo repo has a workflow that starts on every push.
- Over HTTPS, the push needs a token with GitHub's `workflow` scope.
- The workflow file has the same name in every offload, `.github/workflows/gh-offload.yml`. GitHub keeps listing each file name it has seen in a repo, also after the branch is gone.
