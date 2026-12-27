"""Offline regression checks. Run from the repository root."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import os
import pty
import select
import unittest

ROOT = Path.cwd()
PARTS = ROOT / "scripts/bootstrap"
# Ubuntu's /etc/zsh/zshrc runs compinit, which prompts on CI about directory permissions.
NO_GLOBAL_COMPINIT = {"skip_global_compinit": "1"}


def fragments(*names):
    return "\n".join((PARTS / name).read_text() for name in names) + "\n"


class Regression(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.env = dict(PATH=f"{self.dir}:/usr/bin:/bin", HOME=tmp.name)

    def stub(self, name, code):
        path = self.dir / name
        path.write_text("#!/bin/bash\nset -eu\n" + code)
        path.chmod(0o755)

    def shell(self, code, success=True, **env):
        result = run(["bash"], input=code, cwd=self.dir, env={**self.env, **env},
                     text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr + result.stdout)
        return result.stdout

    def test_zasync_cache(self):
        script = (PARTS / "zasync").read_text()
        cache = self.dir / "cache"
        dest = cache / "zsh/zasync"
        self.stub("git", "exit 1")
        code = "set -eu\n" + script
        self.shell(code, False, XDG_CACHE_HOME=str(cache))
        self.assertFalse(dest.exists())
        self.assertEqual(list(dest.parent.iterdir()), [])
        dest.mkdir()
        (dest / "zasync").write_text("local copy")
        self.shell(code, XDG_CACHE_HOME=str(cache))
        self.assertEqual((dest / "zasync").read_text(), "local copy")

    def test_missing_image(self):
        self.stub("docker", "exit 1")
        self.shell(f'bash "{ROOT}/tests/run.sh" missing', False)

    def test_wsl(self):
        code = (ROOT / "arch/arch-init.sh").read_text()
        function = code[code.index("update_wsl()"):code.index("if [[ -f /etc/wsl.conf")]
        for before, after in [
            ("[user]\ndefault=old\n[boot]\nsystemd=true\n",
             "[user]\ndefault=mt\n[boot]\nsystemd=true\n"),
            ("", "[user]\ndefault=mt\n"),
            ("[boot]\na=b\n", "[boot]\na=b\n[user]\ndefault=mt\n"),
        ]:
            for data in [before, after]:
                (self.dir / "conf").write_text(data)
                self.assertEqual(self.shell(function + "update_wsl conf", NEW_USER="mt"), after)

    def test_remote_conversion(self):
        installer = (ROOT / "scripts/git-remote-changer.sh").read_text()
        self.shell(installer.replace("/etc/profile.d/gitRemoteChanger.sh", '"$HOME/remote"'))
        self.shell("git init -q")
        self.shell('source ./remote; git-ssh', False)
        self.shell("git remote add origin https://host/team/repo.git")

        def convert(command):
            return self.shell(f"set -e; source ./remote; {command}; git config --get remote.origin.url").strip()

        self.assertEqual(convert("git-ssh"), "git@host:team/repo.git")
        self.assertEqual(convert("git-ssh"), "git@host:team/repo.git")
        self.assertEqual(convert("git-https"), "https://host/team/repo.git")
        self.shell("git config url.https://mirror/.insteadOf https://host/")
        self.assertEqual(convert("git-ssh"), "git@host:team/repo.git")
        for url in ("https://user@host/team/repo", "https://host:8443/team/repo",
                    "ssh://git@host:2222/team/repo", "../local"):
            self.shell('git remote set-url origin "$URL"', URL=url)
            self.assertEqual(convert("git-ssh"), url)
            self.assertEqual(convert("git-https"), url)

        self.shell("git remote set-url --add origin https://host/another.git")
        self.shell("source ./remote; git-ssh", False)
        self.assertEqual(self.shell("git config --get-all remote.origin.url").splitlines(),
                         ["../local", "https://host/another.git"])

    def test_versions(self):
        self.stub("curl", """echo '{"latest":"'"${LATEST:-12.10.0}"'"}'""")
        script = f'bash "{ROOT}/.github/scripts/version.sh"'
        self.env.update(GITHUB_OUTPUT="out", GITHUB_REF_TYPE="branch", RELEASE="")
        self.shell("git init -q; git -c user.name=test -c user.email=test@example.org commit -qm init --allow-empty")
        self.shell(script, False)
        self.shell("git tag pnpm12.9.0; git tag pnpm12.10.0; git tag pnpm13.0.0-rc; git tag v100")
        self.shell(script)
        self.assertEqual((self.dir / "out").read_text(), "version=12.10.0\n")
        self.shell("git tag pnpm13.0.0")
        for latest, expected in (("12.9.0", "12.10.0"), ("13.0.0", "13.0.0")):
            (self.dir / "out").unlink()
            self.shell(script, LATEST=latest)
            self.assertEqual((self.dir / "out").read_text(), f"version={expected}\n")
        for bad in ("12.1.1", "13.0.0-rc", "garbage"):
            self.shell(script, False, RELEASE=bad)

    def test_musl_environment(self):
        for machine, arch in [("x86_64", "x64-musl"), ("aarch64", "arm64-musl")]:
            self.stub("uname", "echo " + machine)
            self.stub(".local-fnm", "exit 0")
            dest = self.dir / ".local/share/fnm"
            dest.mkdir(parents=True, exist_ok=True)
            (self.dir / ".local-fnm").replace(dest / "fnm")
            self.shell(fragments("header", "musl") +
                       f'test "$FNM_ARCH" = "{arch}" && test -n "$FNM_NODE_DIST_MIRROR"')

    def test_available_musl_lts(self):
        self.stub("curl", """cat <<'JSON'
[
  {"version":"v28.0.0","lts":false,"files":["linux-x64-musl"]},
  {"version":"v26.11.0","lts":"L","files":["linux-arm64-musl"]},
  {"version":"v26.9.0","lts":"L","files":["linux-x64-musl"]},
  {"version":"v26.10.0","lts":"L","files":["linux-x64-musl"]}
]
JSON""")
        script = (PARTS / "musl-lts").read_text()
        code = 'set -eu -o pipefail\nFNM_NODE_DIST_MIRROR=fixture\n' + script + 'echo "$node_release"'
        self.assertEqual(self.shell(code, FNM_ARCH="x64-musl").strip(), "v26.10.0")
        self.assertEqual(self.shell(code, FNM_ARCH="arm64-musl").strip(), "v26.11.0")
        self.shell(code, False, FNM_ARCH="missing")

    def test_installer_errors_and_rerun(self):
        self.stub("fnm", "exit 0")
        self.stub("curl", """if [[ $FAIL == curl ]]; then exit 22; fi
cat > "$4" <<'INSTALL'
[[ $PNPM_NO_MODIFY_PATH == 1 ]] || exit 1
mkdir -p "$PNPM_HOME/bin"
printf '#!/bin/bash\\n[[ $FAIL != pnpm ]]\\n' > "$PNPM_HOME/bin/pnpm"
chmod +x "$PNPM_HOME/bin/pnpm"
INSTALL
""")
        code = fragments("header") + "node_release=--lts\n" + fragments("tools") + "echo done"
        for failure in ("curl", "pnpm"):
            self.assertNotIn("done", self.shell(code, False, FAIL=failure))
        for _ in range(2):
            self.shell(code, FAIL="")
        self.assertEqual((self.dir / ".nirc").read_text(), "defaultAgent=pnpm\nglobalAgent=pnpm\n")

    def test_complete_piped_installers(self):
        # Redirect the embedded profile writer into the fixture. Never invoke sudo.
        self.stub("sudo", 'exec "$@"')
        self.stub("id", "echo developer")
        self.stub("usermod", 'echo "$@" >> "$HOME/accounts"')
        for cmd in ("apk", "apt-get", "pacman", "zsh", "fnm", "wget"):
            self.stub(cmd, "exit 0")
        self.stub("zsh", """if [[ $1 == -lic ]]; then echo "0 $HOME/.oh-my-zsh/custom" > "$4/probe"; fi""")
        self.stub("git", """if [[ $1 == init ]]; then mkdir -p "$3/.git"
elif [[ $3 == checkout ]]; then echo true > "$2/F-Sy-H.plugin.zsh"; echo true > "$2/zasync"; fi""")
        self.stub("unzip", 'cp "$HOME/fnm" "$4/fnm"')
        self.stub("env", """[[ $* == *"zsh -lic"* || $* == *"zsh -lc"* ]]""")
        self.stub("curl", """if [[ $2 == */index.json ]]; then
  echo '[{"version":"v26.0.0","lts":"L","files":["linux-x64-musl","linux-arm64-musl"]}]'
elif [[ $1 == -fsSL && $2 == -o ]]; then
  echo 'mkdir -p "$HOME/.oh-my-zsh"; touch "$HOME/.oh-my-zsh/oh-my-zsh.sh"; echo "# config" > "$HOME/.zshrc"' > "$3"
else
  echo 'mkdir -p "$PNPM_HOME/bin"; cp "$HOME/fnm" "$PNPM_HOME/bin/pnpm"' > "$4"
fi""")
        for distro in ("arch", "alpine", "ubuntu"):
            home = self.dir / distro
            home.mkdir()
            (home / "fnm").symlink_to(self.dir / "fnm")
            installer = (ROOT / distro / f"{distro}-node-dev.sh").read_text()
            self.assertNotIn("/etc/passwd", installer)
            installer = installer.replace("/etc/profile.d/gitRemoteChanger.sh", '"$HOME/remote"')
            for _ in range(2):
                out = self.shell(installer, HOME=str(home))
                self.assertIn("Installation complete", out)
            self.assertEqual((home / "accounts").read_text().splitlines(),
                             [f"-s {self.dir}/zsh developer"] * 2)
            for name in (".zshrc", ".zshenv", ".zprofile", ".profile"):
                self.assertEqual((home / name).read_text().count("then . "), 1, name)
            self.assertEqual((home / ".linux-stuff.zsh").read_text(), (ROOT / "scripts/interactive.zsh").read_text())
            self.assertEqual("FNM_ARCH" in (home / ".linux-stuff-path.sh").read_text(), distro == "alpine")
            self.assertEqual((home / ".nirc").read_text().count("defaultAgent=pnpm"), 1)

    def install_profile(self):
        """Tools in unusual directories, known only to the installer."""
        tools = self.dir / "my tools"
        self.stub("fnm", "exit 0")
        for name in ("fnm/fnm", "pnpm/bin/pnpm", "pnpm/bin/ni", "fnm/aliases/default/bin/node", "fnm/aliases/default/bin/pnpm"):
            path = tools / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch(mode=0o755)
        (self.dir / ".bash_profile").touch()
        hook = f'cp "{ROOT}/scripts/interactive.zsh" "$tmp/interactive.zsh"\n'
        for _ in range(2):
            self.shell(fragments("header") + hook + fragments("profile"),
                       FNM_DIR=str(tools / "fnm"), PNPM_HOME=str(tools / "pnpm"))
        return [str(tools / name) for name in ("fnm", "pnpm/bin", "fnm/aliases/default/bin")]

    def clean(self, *command, path="/usr/bin:/bin", **env):
        result = run(command, env={"HOME": str(self.dir), "PATH": path, **NO_GLOBAL_COMPINIT, **env}, text=True, capture_output=True)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout.strip()

    def test_profile_finds_recorded_tools(self):
        managed = self.install_profile()
        self.assertFalse((self.dir / ".profile").exists())
        for shell in (("zsh", "-c"), ("zsh", "-lc"), ("bash", "-lc")):
            # The caller's toolchain stays first, and nesting adds nothing.
            for command in ('echo "$PATH"', f'{shell[0]} {shell[1]} \'echo "$PATH"\''):
                path = self.clean(*shell, command, path="/caller/bin:/usr/bin:/bin").split(":")
                self.assertEqual(path[0], "/caller/bin")
                self.assertEqual([entry for entry in path if entry in managed], managed)

    def test_profile_keeps_a_foreign_file(self):
        foreign = self.dir / ".linux-stuff.zsh"
        foreign.write_text("mine")
        self.shell(fragments("header") + 'touch "$tmp/interactive.zsh"\n' + fragments("profile"), False,
                   FNM_DIR="/fnm")
        self.assertEqual(foreign.read_text(), "mine")
        self.assertFalse((self.dir / ".linux-stuff-path.sh").exists())

    def test_interactive_path(self):
        managed = self.install_profile()
        self.stub("my tools/fnm/fnm", """dir=$(mktemp -d "$HOME/fnm_multishells.XXXX")/fnm_multishells/1
mkdir -p "$dir/bin"; touch "$dir/bin/pnpm"; chmod +x "$dir/bin/pnpm"
echo "export FNM_MULTISHELL_PATH=$dir PATH=$dir/bin:\\$PATH; _fnm_autoload_hook() { :; }" """)
        # An old installation, or a delegated .zshrc, that already loads fnm.
        rc = (self.dir / ".zshrc").read_text()
        for shells, prefix in ((2, ""), (4, 'eval "$(fnm env)"\n')):
            (self.dir / ".zshrc").write_text(prefix + rc)
            path = self.clean("zsh", "-ic", "zsh -ic 'echo $PATH'", path="/usr/bin:/bin:/usr/bin").split(":")
            self.assertEqual(path[0], managed[1])
            self.assertEqual(sum("fnm_multishells" in entry for entry in path), 1, path)
            self.assertEqual(len(path), len(set(path)))
            self.assertEqual(len(list(self.dir.glob("fnm_multishells.*"))), shells)

    def test_trace_skips_the_prompt(self):
        (self.dir / ".zshrc").write_text(f"""PROMPT='READY%# '
setopt prompt_subst
precmd() {{ : prompt-noise; }}
greet() {{ : inside-greet; }}
source "{ROOT}/scripts/interactive.zsh"
source "{ROOT}/scripts/interactive.zsh"
""")
        pid, tty = pty.fork()
        if pid == 0:
            os.execvpe("zsh", ["zsh", "-i"], {"HOME": str(self.dir), "PATH": "/usr/bin:/bin", "TERM": "xterm", **NO_GLOBAL_COMPINIT})

        def send(line):
            if line:
                os.write(tty, line.encode() + b"\r")
            out = b""
            while not (out.count(b"READY") and not select.select([tty], [], [], 0.3)[0]):
                self.assertTrue(select.select([tty], [], [], 10)[0], out)
                out += os.read(tty, 65536)
            return out.decode()

        try:
            send("")
            send("set -x")
            out = send("greet; false")
            self.assertIn("inside-greet", out)
            self.assertNotIn("prompt-noise", out)
            self.assertIn("status=1", send("echo status=$?"))
            self.assertIn("prompt-noise", send("precmd"))  # Called by the user, so traced.
            send("set +x")
            self.assertNotIn("inside-greet", send("greet"))
        finally:
            os.close(tty)
            os.waitpid(pid, 0)

    def test_final_check(self):
        self.stub("env", 'echo "$NOISE"; [[ $* == *"$BROKEN"* ]] && exit 1; [[ $* == *"-u FNM_DIR -u PNPM_HOME"* ]]')
        self.stub("sudo", "exit 0")
        self.stub("usermod", "exit 0")  # The suite may run as root.
        code = fragments("header", "finish")
        self.shell(code, SHELL="zsh", NOISE="", BROKEN="none")
        for noise in ("init:39: terminfo[kcbt]: parameter not set", "[oh-my-zsh] plugin 'F-Sy-H' not found"):
            self.shell(code, False, SHELL="zsh", NOISE=noise, BROKEN="none")
        for broken in ("zsh -lic", "zsh -lc"):
            self.shell(code, False, SHELL="zsh", NOISE="", BROKEN=broken)

    def test_standalone_fnm(self):
        self.stub("uname", "echo x86_64")
        self.stub("wget", "exit 0")
        self.stub("unzip", 'touch "$4/fnm"')
        code = (ROOT / "alpine/scripts/install-fnm.sh").read_text()
        self.shell(code, FNM_DIR=str(self.dir / "custom"))
        self.assertEqual(self.clean("zsh", "-c", 'command -v fnm; echo $FNM_ARCH').splitlines(),
                         [str(self.dir / "custom/fnm"), "x64-musl"])

    def test_delegated_zshrc_is_not_duplicated(self):
        omz = self.dir / ".oh-my-zsh"
        omz.mkdir()
        (omz / "oh-my-zsh.sh").touch()
        (self.dir / "config").write_text('omz() { :; }\nZSH_CUSTOM="$HOME/my custom"\n')
        rc = self.dir / ".zshrc"
        rc.write_text('source "$HOME/config"\n')
        self.stub("git", 'if [[ $1 == init ]]; then mkdir -p "$3/.git"; fi')
        self.shell(fragments("header", "omz", "zsh", "autocomplete"))
        self.assertEqual(rc.read_text(), 'source "$HOME/config"\n')
        self.assertTrue((self.dir / "my custom/plugins/zsh-autocomplete/.git").is_dir())
        # A comment is not a configuration.
        rc.write_text("# source oh-my-zsh.sh\n")
        self.shell(fragments("header", "omz", "zsh"))
        self.assertIn('\nsource "$HOME/.oh-my-zsh/oh-my-zsh.sh"\n', rc.read_text())
        # Not loaded for an automated shell, but still configured.
        rc.write_text("return\nsource ~/.oh-my-zsh/oh-my-zsh.sh\n")
        self.shell(fragments("header", "omz", "zsh"))
        self.assertEqual(rc.read_text().count("oh-my-zsh.sh"), 1)

    def test_unfinished_shell_setup_starts_over(self):
        omz = self.dir / ".oh-my-zsh"
        zshrc = self.dir / ".zshrc"
        zshrc.write_text("# mine")
        self.stub("zsh", 'echo "1 $HOME/.oh-my-zsh/custom" > "$4/probe"')
        self.stub("locale", "echo C.utf8")
        # Like zsh-in-docker: Oh My Zsh first, then the clones, .zshrc last.
        self.stub("curl", """cat > "$3" <<'INSTALL'
set -e
mkdir "$HOME/.oh-my-zsh"
[ "$FAIL" = download ] || touch "$HOME/.oh-my-zsh/oh-my-zsh.sh"
echo "# stock" > "$HOME/.zshrc"
[ "$FAIL" != clone ]
echo "LANG='en_US.UTF-8' TERM=$TERM" > "$HOME/.zshrc"
INSTALL""")
        code = fragments("header", "omz", "zsh") + "echo done"
        for failure in ("clone", "download"):
            self.assertNotIn("done", self.shell(code, False, FAIL=failure))
        self.shell(code, FAIL="", TERM="dumb")
        self.assertEqual(zshrc.read_text().splitlines()[0], "LANG='C.UTF-8' TERM=${TERM:-}")
        self.assertFalse((self.dir / ".oh-my-zsh.unfinished").exists())
        backups = [path.read_text() for path in self.dir.glob(".zshrc.backup.*")]
        self.assertIn("# mine", backups)

        # A complete installation is left alone.
        zshrc.write_text("# edited, sources oh-my-zsh.sh")
        (omz / "keep").touch()
        self.shell(code, FAIL="clone")
        self.assertEqual(zshrc.read_text(), "# edited, sources oh-my-zsh.sh")
        self.assertTrue((omz / "keep").exists())

    def test_highlighter_repair(self):
        custom = self.dir / "custom space"
        dest = custom / "plugins/F-Sy-H"
        dest.mkdir(parents=True)
        (dest / "keep").touch()
        code = (ROOT / "scripts/install-fsh.sh").read_text()
        self.env["ZSH_CUSTOM"] = str(custom)
        self.stub("git", "exit 1")
        self.shell(code, False)
        self.assertTrue((dest / "keep").exists())
        self.stub("git", """if [[ $1 == init ]]; then mkdir -p "$3/.git"
elif [[ $3 == checkout ]]; then echo true > "$2/F-Sy-H.plugin.zsh"; fi""")
        self.stub("zsh", "exit 0")
        self.shell(code)
        self.assertTrue((dest / "F-Sy-H.plugin.zsh").exists())
        self.assertEqual(len(list(dest.parent.glob("F-Sy-H.backup.*/keep"))), 1)
        self.stub("git", "exit 1")
        self.shell(code)

    def test_release_retry(self):
        self.stub("git", "exit 0")  # Already tagged, with missing images.
        self.stub("gh", 'echo "$@"')
        self.stub("curl", """case "$4" in
  *registry*) echo '{"versions":{"12.29.0":{},"12.30.0-beta":{},"10.2.3":{}}}' > "$6" ;;
  *) echo '{"results":[],"next":null}' > "$6" ;;
esac""")
        out = self.shell(f'bash "{ROOT}/.github/scripts/new_release_check_pnpm.sh"',
                         GITHUB_REPOSITORY="Test/Example")
        self.assertEqual(out.strip(), "workflow run images.yml --ref main -f release=12.29.0")

    def test_no_node_probe(self):
        from drive import scenario_pnpm
        from unittest.mock import patch

        def invoke(cmd, **kwargs):
            return run(["sh", "-c", cmd[-1]], env=self.env, cwd=self.dir, **kwargs)

        self.stub("node", "echo 1.2.3")
        self.stub("zsh", "echo 1.2.3")
        self.stub("pnpm", "exec node")
        from subprocess import CalledProcessError
        with patch("drive.subprocess.run", side_effect=invoke):
            with self.assertRaises(CalledProcessError):
                scenario_pnpm("mock")
            self.stub("pnpm", "echo 12.29.0")
            self.assertEqual(scenario_pnpm("mock")["no_node_version"], "12.29.0")

    def test_promotion(self):
        self.stub("git", "echo refs/tags/pnpm12.29.0")
        self.stub("docker", 'echo "$@"')
        self.stub("curl", """if [[ $* == *dist-tags* ]]; then echo '{"latest":"12.29.0"}'; else echo "$STATUS"; fi""")
        self.env.update(GITHUB_REPOSITORY="Test/Example", PIN="true", RUN="test",
                        PNPM_VERSION="12.29.0")
        script = f'bash "{ROOT}/.github/scripts/promote.sh"'
        self.shell(script, False, STATUS="500")
        self.assertNotIn("test/example:arch-node_pnpm", self.shell(script, STATUS="200"))
        out = self.shell(script, STATUS="404")
        self.assertEqual(out.count("_pnpm12.29.0"), 8)
        self.assertEqual(out.count("-arm64"), 12)
        old = self.shell(script, STATUS="404", PNPM_VERSION="12.28.0")
        self.assertEqual(old.count("imagetools"), 8)
        self.stub("git", "echo refs/tags/pnpm12.29.0; echo refs/tags/pnpm13.0.0")
        early = self.shell(script, STATUS="404", PNPM_VERSION="13.0.0")
        self.assertEqual(early.count("imagetools"), 8)
        self.assertEqual(self.shell(script, STATUS="404").count("imagetools"), 24)


if __name__ == "__main__":
    unittest.main(verbosity=2)
