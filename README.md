# ZeroAE Claude Code Plugins

A collection of Claude Code plugins for ZeroAE development standards and workflows.

> **⚠️ Important:** Make sure you trust a plugin before installing, updating, or using it. Review each plugin's source code and documentation before use.

## Available Plugins

| Plugin | Description |
|--------|-------------|
| [`zstd`](plugins/zstd/) | Organization-wide development standards and conventions |
| [`cspy`](plugins/cspy/) | Architecture patterns from [Cosmic Python](https://cosmicpython.com) for domain-driven design |
| [`dynamodb`](plugins/dynamodb/) | DynamoDB single-table design patterns, schema design and audits, based on Rick Houlihan's re:Invent talks |
| [`vidref`](plugins/vidref/) | Extract transcripts and screenshots from videos for skill reference material |
| [`zae`](plugins/zae/) | Hand-picked skills from other plugins, pinned to an upstream commit, plus our own |
| [`antt`](plugins/antt/) | Write and check [AnTT](https://github.com/anthropics/rattle/tree/main/antt) proofs: a skill, a language server and the checker from npm |

## Installation

For Antigravity, install any plugin directly from GitHub or a local checkout:

```bash
agy plugin install https://github.com/zeroae/skills/tree/main/plugins/{plugin-name}
```

Or register all plugins from a local checkout in `~/.gemini/config/plugins.json` (or `.agents/plugins.json`):

```json
{
  "entries": [
    { "path": "/path/to/skills/plugins" }
  ]
}
```

For Codex CLI, see [zae’s setup instructions](plugins/zae/README.md#codex-cli).
For Claude Code, install any plugin with the following commands.

```
/plugin marketplace add zeroae/skills
/plugin install {plugin-name}@zeroae
```

Or browse in `/plugin > Discover`

## Plugin Structure

Each plugin follows a standard structure:

```
plugin-name/
├── .claude-plugin/
│   └── plugin.json      # Claude Code manifest (required)
├── .antigravity-plugin/
│   └── plugin.json      # Antigravity manifest (required)
├── skills/              # Skill definitions (optional)
├── agents/              # Agent definitions (optional)
├── commands/            # Slash commands (optional)
├── hooks.json           # Antigravity lifecycle hooks (optional)
├── hooks/hooks.json     # Claude Code & Codex lifecycle hooks (optional)
├── references/          # Shared documentation (optional)
├── .mcp.json            # MCP server configuration (optional)
└── README.md            # Documentation
```

## Contributing

To add a new plugin:

1. Create plugin directory under `plugins/`
2. Add `.claude-plugin/plugin.json` and `.antigravity-plugin/plugin.json` manifests
3. Run `./scripts/validate-plugins.sh` to validate
4. Submit a pull request

## Development

Plugins are validated automatically on commit and in CI:

```bash
./scripts/validate-plugins.sh
```

## Documentation

For more information on developing Claude Code plugins, see the [official documentation](https://code.claude.com/docs/en/plugins).
