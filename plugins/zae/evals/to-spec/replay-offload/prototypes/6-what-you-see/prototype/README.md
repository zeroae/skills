# PROTOTYPE, throwaway: what you see during an offload, and how you leave it

For [issue 6](https://github.com/zeroae/gh-offload/issues/6). It plays made-up offloads and starts nothing.

- In a terminal: `node prototype/see.js four table cancel` (`| cat` shows what an agent gets). The first lines of `see.js` list the choices.
- As a page: open `prototype/page.html`. Build it again after a change to `ui.js` with `node prototype/build.js`.

`ui.js` holds the three layouts, the three meanings of Ctrl-C, and the exit codes.

Two probes of `gh` 2.104.0 on Linux: `probe-signals` is an extension that logs the signals it gets, and `probe-keys.py` presses keys in a pseudo-terminal. They showed:

- `gh` passes an extension's exit code on unchanged (0, 1, 7, 125, 130 and 200 tried).
- A signal ends `gh` at once. The extension goes on by itself, and learns of the signal only when it was sent to the whole process group.
- With the terminal in raw mode, Ctrl-C reaches the extension as a key. Then `gh` waits for it, and its exit code counts.
