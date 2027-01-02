# PROTOTYPE: output windows

Throwaway code for [issue 13](https://github.com/zeroae/gh-offload/issues/13): do lines show while a command still runs? The verdict is in the issue.

It needs `git`, `gh` and `python3`, and a private repo that the CI runners serve. One offload, three pieces, about 6 minutes.

```bash
python3 windows.py OWNER/REPO out    # push, follow through the windows, cancel piece two, delete the branch
python3 report.py out                # lateness, gaps, repeats, skipped windows, size of the list of jobs
```

- `show-window`: what one window runs, on the runner.
- `windows.py`: generates the workflow and follows it.
- `pieces/`: the three commands.
