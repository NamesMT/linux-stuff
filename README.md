# [namesmt/linux-stuff](https://github.com/NamesMT/linux-stuff) - [Dockerhub link](https://hub.docker.com/r/namesmt/linux-stuff)
![Docker Pulls](https://img.shields.io/docker/pulls/namesmt/linux-stuff)
![Docker Image Size (alpine-node)](https://img.shields.io/docker/image-size/namesmt/linux-stuff/alpine-node?label=image%20size%3Anode)
![Docker Image Size (alpine-node-aws-dev)](https://img.shields.io/docker/image-size/namesmt/linux-stuff/alpine-node-aws-dev?label=image%20size%3Anode-aws-dev)
![Docker Image Size (arch-node)](https://img.shields.io/docker/image-size/namesmt/linux-stuff/arch-node?label=image%20size%3Aarch-node)
![Docker Image Size (arch-node-aws-dev)](https://img.shields.io/docker/image-size/namesmt/linux-stuff/arch-node-aws-dev?label=image%20size%3Aarch-node-aws-dev)

### Features:

- Latest Node LTS & pnpm (**node** tag)
  - pnpm is a standalone binary, so it keeps working when the Node version changes
  - [@antfu/ni](https://github.com/antfu/ni)
- aws-cli v2 from the distro repo (**aws** tag)
- git + Oh My Zsh! (**dev** tag)
  - `git-ssh` and `git-https` switch a single `origin` between `https://host/team/repo` and `git@host:team/repo`.
    URLs with embedded HTTPS credentials or custom ports stay unchanged. The helpers refuse multiple origin URLs.
  - Theme: [spaceship](https://spaceship-prompt.sh/)
    - SPACESHIP_USER_SHOW=false
    - SPACESHIP_DIR_TRUNC_REPO=false
  - Plugins:
    - command-not-found
    - git
    - z
    - https://github.com/zsh-users/zsh-autosuggestions
    - https://github.com/zsh-users/zsh-completions
    - https://github.com/z-shell/F-Sy-H
    - https://github.com/marlonrichert/zsh-autocomplete *(pinned to `750cf53`)*
- These common packages are installed for all:
  - `zip` `unzip` `jq` `sudo` `less` `zsh` `curl` `wget`
  - *alpine-only:* `gcompat` `libstdc++`

---

### Use:

*(new versions are auto-built on new pnpm releases for now, their release cycle is good anchor point for new images, as well as I like to micro-optimize my CI build time by using the exact pnpm version :D)*

Available on Docker registry:
```sh
docker run -it --rm namesmt/linux-stuff:alpine-node-dev

# For CIs, you should pin the version: 
docker run -it --rm namesmt/linux-stuff:alpine-node-dev_pnpm12.29.0

# (For older versions, check `namesmt/images-alpine` image)
```

#### Arch:

Available on Docker registry: *(Arch builds mirror the Alpine ones on an `archlinux:latest` base — Node from the official LTS image, pnpm as the same standalone binary, same zsh/oh-my-zsh dev setup, same distro aws-cli v2)*
```sh
docker run -it --rm namesmt/linux-stuff:arch-node-dev

# For CIs, you should pin the version:
docker run -it --rm namesmt/linux-stuff:arch-node-dev_pnpm12.29.0

# (For older versions, check `namesmt/images-arch` image)
```

### Available Scripts:

Run the dev installers as your intended login user with Bash and sudo available.
They change that account’s shell, install system packages, configure Zsh, and install Git helpers under /etc/profile.d.
Back up custom shell configuration first. Existing Oh My Zsh installations keep their theme and plugin list.
If the Zsh setup is interrupted, run the installer again. It starts that step over and keeps the previous
`~/.oh-my-zsh` and `~/.zshrc` beside the originals as `.backup.*`.
If you repaired it by hand, delete `~/.oh-my-zsh.unfinished` first.
On a minimal Alpine installation, install Bash, wget and sudo as root before starting.

The dev installers add one line to each startup file and keep the rest in two files that a rerun updates:

- `~/.linux-stuff-path.sh`, for every Zsh and for Bash login shells, appends fnm, pnpm and the default Node
  to `PATH`. Tools already on `PATH` keep priority.
- `~/.linux-stuff.zsh`, for interactive Zsh, loads fnm, puts the standalone pnpm first and restores the Node and
  Yarn completions. It also keeps prompt and plugin internals out of `set -x`. While tracing, `$pipestatus` and
  your own `DEBUG` trap are not preserved.

If you manage `~/.zshrc` with a dotfiles tool, keep its `.linux-stuff.zsh` line at the end.
For automation, prefer `zsh -c` or `bash -lc`. A plain `bash -c` reads no startup file.

If Oh My Zsh reports a missing F-Sy-H plugin, run this in the affected Zsh session.
The helper preserves an incomplete directory as a sibling backup and leaves a readable, nonempty entrypoint alone.

```zsh
curl -fsSL https://raw.githubusercontent.com/NamesMT/linux-stuff/main/scripts/install-fsh.sh |
  bash -s -- "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}" && exec zsh -l
```

#### Alpine:

##### `alpine-node-dev` dev environment setup:

*(Tips: Follow [Yuka](https://github.com/yuk7/AlpineWSL)'s instruction to install Alpine WSL2)*

The Alpine installer selects the newest Node LTS release with a musl build for your CPU. The mirror may list newer releases before it has binaries for every architecture.

Run `alpine-node-dev` script: *([`fnm`](https://github.com/Schniz/fnm) included to manage node version)*
```sh
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/alpine/alpine-node-dev.sh -O- | bash
```

##### Install [fnm](https://github.com/Schniz/fnm) - Fast Node Manager, similar to `nvm`

```sh
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/alpine/scripts/install-fnm.sh -O- | bash
```
This adds the same two files.

##### Install Docker

```sh
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/alpine/scripts/install-docker.sh -O- | sh
```
Run as root. OpenRC starts Docker at boot. Under WSL without OpenRC, use
`sh ~/alpine.docker.service.sh start` or `stop` as root. The installer leaves cgroup mounts to the host.

##### Bun

Run `sh alpine/scripts/install-bun.sh` from a checkout as root on a fresh Alpine system.
The installer uses native musl binaries and leaves gcompat installed.

##### Install [sgerrand/alpine-pkg-glibc](https://github.com/sgerrand/alpine-pkg-glibc)

Optional x86_64 compatibility helper for software requiring glibc. Only run after independently verifying
the sgerrand signing key and installing it in /etc/apk/keys. The script stops on signature failures or package
conflicts. It does not remove gcompat or force overwrites.
```sh
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/alpine/scripts/install-glibc.sh -O- | sh
```

#### Ubuntu:

##### `ubuntu-node-dev` dev environment setup:

Run `ubuntu-node-dev` script: *([`fnm`](https://github.com/Schniz/fnm) included to manage node version)*
```sh
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/ubuntu/ubuntu-node-dev.sh -O- | bash
```

#### Arch:

##### `arch-init` Arch initialization script:

This script will help you do some initial setup for an Arch Linux installation, like: updating databases (key, packages), updating all packages, create a new user.
```sh
export NEW_USER=yourname && curl -fsSL https://raw.githubusercontent.com/NamesMT/linux-stuff/main/arch/arch-init.sh | bash
```
_Note: please restart the WSL distro if you use WSL after running the init script, this is necessary to apply some WSL-specific setups_

Run initialization as root for a trusted account. It grants wheel sudo access. Set the password with
`passwd "$NEW_USER"` if running without a terminal.

##### Android Studio prerequisites

Run `bash arch/arch-android-studio-libs.sh` from a checkout for the desktop libraries, fonts, JDK 21, Vulkan packages
and the tools `avdmanager` needs. It also covers a headless SDK without Android Studio.
Install Android Studio or the SDK, and configure emulator acceleration, separately.

##### `arch-node-dev` dev environment setup:

Run `arch-node-dev` script: *([`fnm`](https://github.com/Schniz/fnm) included to manage node version)*
```sh
curl -fsSL https://raw.githubusercontent.com/NamesMT/linux-stuff/main/arch/arch-node-dev.sh | bash
```

---

## Build and test

Install Docker with Buildx and fetch the release tags. Run these commands at the repository root.
Use an amd64 machine for Arch. Alpine also supports arm64.

```bash
git fetch --tags
export DISTRO=alpine   # or arch
export PNPM_VERSION=$(git tag --sort=-v:refname --list 'pnpm*' |
  awk '/^pnpm[0-9]+\.[0-9]+\.[0-9]+$/ && substr($0,5)+0 >= 12 { print substr($0,5); exit }')
test -n "$PNPM_VERSION" && docker buildx bake --load && bash tests/images.sh
```

Each distribution has four build targets. The dev and AWS variants inherit the same
tested Node LTS and pnpm version. To build just one target, run
`docker buildx bake --load alpine-node-dev` with the variables above.

### Releases

- `.github/workflows/images.yml` tests both distributions on native runners. Arch uses amd64. Alpine uses amd64 and arm64.
- Successful builds of the newest release refresh the floating tags and legacy mirrors.
  Floating tags move to a new pnpm major only after npm's `latest` tag does.
  Release builds also fill missing `<distro>-<variant>_pnpm<version>` tags. Existing pins are preserved.
- The daily job checks stable npm releases starting at 12.29.0 and requests up to three incomplete releases per run.
  To retry one, dispatch **Build and verify Node images** on main with an existing tagged version such as `12.29.0`.
  Leave the input blank to rebuild only floating tags.
- Temporary `ci-*` tags stage the tested architecture images. Exclude them from deployment automation.
  Each run deletes its own when `DOCKER_HUB_PAT` has delete permission, and warns otherwise.
- The scheduled check looks for missing pins. It cannot repair an already published tag with incorrect contents.
  Verify historical images with `docker run --rm IMAGE pnpm --version` and prefer a verified digest for deployments.

### Development

Host installers are generated from `scripts/bootstrap/` with the Git remote helper and the Zsh completion hook included.
Run `python3 scripts/render.py` after editing those sources and commit the generated scripts.
See [the testing guide](tests/README.md) for offline and container tests.


## Credits:

- [theidledeveloper/aws-cli-alpine](https://github.com/theidledeveloper/aws-cli-alpine): most of starting points

