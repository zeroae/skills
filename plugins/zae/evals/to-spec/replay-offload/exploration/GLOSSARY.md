# gh-offload

A `gh` extension that runs a command from a working tree on the ZeroAE CI runners, and answers as if it had run locally.

## Language

**Offload**:
One command sent to the CI runners, from its **Snapshot** to its exit code. It has an id, and is made of one or more **Pieces**.
_Avoid_: run (GitHub's word for what a workflow does), job, batch

**Snapshot**:
The files of the working tree as they were when the **Offload** started: uncommitted and untracked ones included, ignored ones left out.
_Avoid_: upload, bundle, copy

**Offload branch**:
The temporary branch `offload/<id>` that carries one **Offload**'s **Snapshot**.
_Avoid_: scratch branch, temp branch

**Item**:
One entry of the list that an **Offload** is split by, such as the name of a test group or a numbered share, `7/24`.
_Avoid_: shard, argument

**Piece**:
The part of an **Offload** that one machine can do alone: the command with one **Item**, or the whole command when there is no list.
_Avoid_: shard, job, task

**Preset**:
A named command that a repo keeps with its settings, so that an **Offload** of it needs only the name.
_Avoid_: template, profile, recipe

**Shared build**:
The step of an **Offload** that runs once, before its **Pieces**, and hands its files to each of them.
_Avoid_: prepare job, **Setup**

**Setup**:
The steps that every machine of an **Offload** runs for itself before its part of the work, such as installing a toolchain.
_Avoid_: prepare, bootstrap, **Shared build**

**Failed piece**:
A **Piece** whose command ended by itself with an exit code other than 0, or reached its time limit.
_Avoid_: broken, errored

**Lost piece**:
A **Piece** whose machine was taken away before it passed, or never came. It says nothing about the code under test, whatever exit code it left.
_Avoid_: failed, crashed, interrupted

**Unstarted piece**:
A **Piece** whose command never began although its machine was fine, because its **Setup** or a service failed.
_Avoid_: lost, skipped, failed

**Try**:
One go at a **Piece**, on one machine. A **Piece** can have several, and the newest one is its result.
_Avoid_: attempt, run, rerun
