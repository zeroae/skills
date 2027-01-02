# A preset may name the repo's secrets, and gets no other access

Status: Proposed

`${{ secrets.NAME }}` works in `env`, `services` and `setup` of `.github/offload.yml`. Jobs otherwise only read the repo: `permissions` and `environment` are refused, so the secrets of a GitHub environment stay out of reach. The command adds `id-token: write` only to an offload with a shared build, because the runners' artifact store asks for it. The owner decided this on 2027-01-01.

Unmerged code can read each secret that the file names. That is accepted, since whoever can push a branch can already push a workflow that does the same.

## Considered Options

- **No secrets at all.** It was recommended, since none of the three proving runs needs one. The owner wanted more suites to be able to run.
- **Any permission and environment.** Rejected: it opens runs against real AWS, which are out of scope.
- **No `id-token`, with the shared build in GitHub's own artifacts or cache.** Rejected: GitHub's artifact quota has refused uploads before, and the cache would push out the repo's own entries.

## Consequences

- In an offload with a shared build, the command under test can also get an AWS identity, in any role that trusts every branch of the repo. A limit that must hold belongs in the role's trust.
- A flag can't name a secret: `${{` on the command line stays plain text.
- The setup steps see the secrets in `env`, third-party actions included.
