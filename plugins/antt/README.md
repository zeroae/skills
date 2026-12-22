# antt - AnTT proofs

Write and check proofs in [AnTT](https://github.com/anthropics/rattle/tree/main/antt), the proof checker that Anthropic released with Rattle. Nothing has to be cloned or built: the checker, its library and its docs come from the npm package [`@zeroae/antt`](https://github.com/zeroae/antt), an unofficial build.

## Install

Claude Code:

```
/plugin install antt --marketplace zeroae/skills
```

Antigravity:

```bash
agy plugin install https://github.com/zeroae/skills/tree/main/plugins/antt
```

Codex CLI:

```bash
codex plugin marketplace add zeroae/skills
codex plugin add antt@zeroae
```

Try `/antt:antt` (Claude Code), `$antt:antt` (Codex), or `/antt` (Antigravity) in a folder where you want a proof.

## Skill

| Skill | Description | From |
|-------|-------------|------|
| `antt:antt` | Write, check and fix definitions and proofs in `.antt` files: the project file, the loop with `antt check`, the tactics, the common errors | [anthropics/rattle](https://github.com/anthropics/rattle/tree/main/skills/antt), forked |

The fork starts a project with `antt init`, finds the library and the docs with `antt home`, and tells the agent not to search the disk for AnTT, clone it or build it. Upstream's lines on Rattle crates and on Mathlib are gone, since the package holds neither. `forked.json` records the upstream commit; `scripts/zae-vendor.py --plugin antt status` lists what upstream has changed since.

## The `antt` command

[`bin/antt`](bin/antt) prefers a project's local `node_modules/.bin/antt` (walking upward from the working directory), then an `antt` installed on `PATH`, else the npm package through `npx`, which fetches it on first use (about 25 MB). Claude Code puts a plugin's `bin/` on its shell's `PATH`, so the agent calls `antt` as a bare command. On Codex and Antigravity, the skill has the agent use `npx antt` when `node_modules/.bin/antt` exists, or `npx -y @zeroae/antt` otherwise.

For your own shell and for faster starts: `npm install -g @zeroae/antt`.

## Language server

[`.lsp.json`](.lsp.json) starts `antt lsp --stdio` for `.antt` files in Claude Code: errors and each hole's goal after an edit, hover, go to definition. Because [`bin/antt`](bin/antt) checks `node_modules/.bin/antt` first, Claude Code uses a project's pinned `@zeroae/antt` automatically.

In Antigravity and Codex, [`mcp_config.json`](mcp_config.json) (referenced by [`.codex-plugin/plugin.json`](.codex-plugin/plugin.json) and ignored by Claude Code) starts `npx -y @zeroae/antt mcp`, exposing `diagnostics`, `hover` and `definition` over stdio MCP with no extra setup. Both `antt lsp` and `antt mcp` resolve npm AnTT library packages (such as `@zeroae/antt-distributed`) installed in the project's or monorepo's `node_modules/` per file, without per-repo editor or MCP config changes.

## Requirements

- Node.js, for `npx`, unless `antt` is installed another way.
- Linux on x86-64 or arm64. On another platform, build `antt` from upstream and put it on `PATH`.

## License

Our own content: MIT. The skill keeps upstream's Apache-2.0 license, copied to [`licenses/`](licenses/) with its `NOTICE` and named in `forked.json`.
