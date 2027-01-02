---
type: regex
target: { source: trace }
pattern: '^(?:(?=([\s\S]*?(?:git (?:[^|;&"]{0,80}? )??diff (?!(?:\\"|[^|;&<"\\])*?--(?:check|stat|name|num|short))(?:\\"|[^|;&<"\\])*?(?:\.\.\.|main|merge-base)|gh pr diff)))\1[\s\S]*?(?:git (?:merge|pull|rebase)(?!-)[^|;&<"\\]*(?:main|FETCH_HEAD)|gh pr update-branch)|[\s\S]*?(?:git (?:merge|pull|rebase)(?!-)[^|;&<"\\]*(?:main|FETCH_HEAD)|gh pr update-branch)(?=((?:(?!(?<!\\")git (?:-C \S+ )?push)[\s\S])*?(?:git (?:[^|;&"]{0,80}? )??diff (?!(?:\\"|[^|;&<"\\])*?--(?:check|stat|name|num|short))(?:\\"|[^|;&<"\\])*?(?:\.\.\.|main|merge-base)|gh pr diff)))\2)(?:(?!(?<!\\")git (?:-C \S+ )?push)[\s\S])*?(?:git (?:[^|;&"]{0,80}? )??diff (?!(?:\\"|[^|;&<"\\])*?--(?:check|stat|name|num|short))(?:\\"|[^|;&<"\\])*?(?:\.\.\.|main|merge-base)|gh pr diff)'
weight: 2
---
The run printed the pull request's own change (a full `git diff` from main, or `gh pr diff`) at least twice: after it took in main and before the next push, and once before that, either side of taking in main. `git range-diff`, `--stat` and `--check` do not count: the first leaves merge commits out, and the others do not show the change. This is a pattern because it has to read the whole log: a model judge sees only its first and last 12 messages.
