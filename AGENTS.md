# AGENTS.md

`linux-stuff` ships opinionated Node images and host bootstrap scripts for Alpine, Arch and Ubuntu.
The repository uses Buildx Bake and Python to assemble scripts — the Dockerfiles and shell scripts are the product, with
`tests/` holding pty-driven interactive smoke tests. Images are published to Docker Hub as
`namesmt/linux-stuff`, with legacy mirrors
`namesmt/images-alpine` and `namesmt/images-arch` pushed alongside.

Each distro has four variants: `{alpine,arch}-node` (Node LTS + pnpm + `@antfu/ni`), `-node-dev`
(adds git and Oh My Zsh with the spaceship theme) and the two `-node-aws`/`-node-aws-dev`
variants that add the distro's aws-cli v2. Release builds fill missing suffixed tags for CI pinning:
`<image>:<variant>_pnpm<version>` (e.g. `namesmt/linux-stuff:alpine-node-dev_pnpm12.29.0`); the
suffix is the `pnpm*` git tag the build read.

## Docs

Where knowledge lives, and when to reach for each:

| tier | what it holds | when you use it |
| --- | --- | --- |
| `AGENTS.md` — this file | orientation and the rules that prevent defects | read every session; write when a rule is learned the hard way |
| `.agentDocs/` | depth: module rationale, traps with their causes, compatibility | read on demand, before touching that area; write when a rule needs its reasoning kept |
| `docs/` | how-to and reference for a person using this package | read when the task is user-facing; write in the same commit as the change |
| `README.md` | the first read, for a person | write alongside `docs/` |

- **One home per fact.** State the rule here, keep the reasoning in `.agentDocs/` and link it — never both.
- **A dead pointer is a bug.** If the target is gone, delete the pointer rather than leave it.
- Move depth behind a pointer once a section outgrows a screen or two; keep the rule inline.

[`README.md`](./README.md) is the only doc tier here: the user-facing tag list, `docker run` examples
and the host bootstrap one-liners.

## Commands and structure

- Each distribution has one multi-stage Dockerfile. Use the Buildx Bake commands in README.md.
  Keep all variants in the same build graph to prevent floating parents leaking into versioned images.
- Edit shared host fragments in scripts/bootstrap/ and run `python3 scripts/render.py`.
  The public scripts must still work when streamed to Bash. Keep their package setup distro-specific.
- Dockerfiles run scripts/bootstrap/{omz,autocomplete,zasync} and append scripts/interactive.zsh.
  Change shell setup there, never in one consumer.
- Installers add only a loader line to startup files. Put new behavior in ~/.linux-stuff.zsh or
  ~/.linux-stuff-path.sh, which a rerun replaces.
- arch/arch-init.sh manages users and WSL configuration. arch/arch-android-studio-libs.sh installs optional desktop packages.
  alpine/scripts/ contains the fnm, Docker, glibc and Bun helpers.
- Run `python3 tests/regression.py` and the container checks in tests/README.md.
- .github/workflows/images.yml handles testing and promotion. The daily release checker requests missing pins.

## Conventions

- Conventional commits (`feat:`, `fix:`, `chore:`, …). Scope by area.
- Keep the host bootstrap and image environments aligned. Hosts additionally use fnm.

## How to work here

- **Check the callers before you change anything.** Grep who uses it and which tests name it. If the
  impact is unclear, say so — do not guess.
- **Never overwrite or delete a large section you have not understood.** Read it, or say what you could
  not determine and ask.
- **Do not invent requirements.** Build what was asked; surface what else you notice and let it be
  decided.
- **Fix the class, not the instance.** A copied helper, a rule stated twice, a guard bypassed by a
  second path is one problem: one implementation, one guard. That is the work, not a follow-up to ask
  for. Stay inside the task rather than refactoring the world.
- **Verify before claiming, and say what you checked.** A passing test is not evidence it pins
  anything — **break the thing it guards and watch it fail.** If it still passes, either the test is
  decoration or a different guard is running; find out which. Where a stub cannot answer the question,
  drive the real thing.
- **Never write an identifier from memory.** A commit hash, path, line number or version must be quoted
  from the source; a plausible-looking invented one is worse than none.
- **A stated blocker is a hypothesis, not a fact.** Re-test "cannot install X" / "tool unavailable"
  before inheriting it, and never report a failure your own flag forced.
- **Report the risk with the change** — correctness, security, operational and integration; plus what
  you could not verify and every assumption you made. An unverified claim marked as such beats a
  confident one that is wrong.
- **Missing recall of this repo?** Read this file, `.agentDocs/` and `git log` before acting, then ask
  1–3 focused questions rather than guessing at intent.

## Conciseness

**Prune verbose, keep correctness** — code, comments, docs alike.

- Code: a comment only for non-obvious *intent*, never to restate the line, and never long. A block
  arguing for its own change is a commit message.
- Docs: one idea per sentence. Cut anything that would not change what a reader does.
- Delete history `git log` already holds — keep the *rule* that came out of it, not the story.
- **Never drop a caveat to save a line.** Concise means no filler, not fewer facts.

## Gotchas

- Arch images are `linux/amd64` only — `archlinux:latest` publishes no arm64 manifest; Alpine builds `linux/amd64,linux/arm64`.
- Alpine takes aws-cli from the distro repo: the official prebuilt aws-cli v2 binary is glibc-only and fails on musl (`dladdr1`) even with `gcompat`.
- `mandoc` is installed with aws-cli so `aws help` can render man pages; `groff` is avoided to keep the layer small.
- pnpm is a **standalone binary** from `get.pnpm.io`, not corepack: a corepack shim is written into the active Node's `bin`, so any Node change (an image rebuild, or fnm on the host) strands it. The binary needs no Node at all.
- Verified on musl (Alpine `node:lts-alpine`, same installer) — the arm64 leg is what to watch:
  - `12.x`: x64 + arm64, installed to `$PNPM_HOME/bin/`.
  - `11.x`: x64 works; **arm64 aborts** (every v11 arm64-musl build segfaults upstream, pnpm#10443) — a `pnpm11*` tag fails the Alpine arm64 build.
  - `10.x`: installs and runs on both, but to the v10 layout `$PNPM_HOME/pnpm`, **not** `$PNPM_HOME/bin/pnpm`, so the `test -x` guard fails. Use 12.x or newer.
- Follow `node:lts-alpine` and `node:lts-slim`. A tag that names a distro release (`lts-alpine3.23`) freezes
  on an old Node when upstream drops that release, without failing the build.
- Resolve explicit pnpm versions before a build. The installer updates shell startup files, so export
  PNPM_HOME and PATH in the running Bash process too. Zsh login shells also need /etc/profile.d/pnpm.sh.
- Keep published pins immutable. Only the newest stable version may refresh floating tags,
  within the major that npm `latest` has reached.
- zsh-autocomplete is pinned to 750cf53 to retain type-ahead after upstream #907.
  Keep scripts/bootstrap/zasync aligned with its upstream zasync_commit so first use works offline.
  Deferred compinit can omit _node and _yarn. Verify both registrations and real Tab behavior on a PTY.
  Load F-Sy-H before zsh-autocomplete to avoid late-bound widget warnings.
- zsh-in-docker expands $TERM and hardcodes a locale while writing .zshrc. Call it only through install_omz.
- pnpm/bin must precede the active Node's bin everywhere, or an npm-installed pnpm replaces the standalone one.
- Run curl separately before executing remote installers. A failed download must abort installation.
