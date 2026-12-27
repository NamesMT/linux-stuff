"""Offline regression checks. Run from the repository root."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import unittest

ROOT = Path.cwd()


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
        script = (ROOT / "scripts/bootstrap/zasync").read_text()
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
            parts = ROOT / "scripts/bootstrap"
            self.shell((parts/"header").read_text() + (parts/"musl").read_text() +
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
        script = (ROOT / "scripts/bootstrap/musl-lts").read_text()
        code = 'set -eu -o pipefail\nFNM_NODE_DIST_MIRROR=fixture\n' + script + 'echo "$node_release"'
        self.assertEqual(self.shell(code, FNM_ARCH="x64-musl").strip(), "v26.10.0")
        self.assertEqual(self.shell(code, FNM_ARCH="arm64-musl").strip(), "v26.11.0")
        self.shell(code, False, FNM_ARCH="missing")

    def test_installer_errors_and_rerun(self):
        self.stub("fnm", "exit 0")
        self.stub("curl", """if [[ $FAIL == curl ]]; then exit 22; fi
cat > "$4" <<'INSTALL'
mkdir -p "$PNPM_HOME/bin"
printf '#!/bin/bash\\n[[ $FAIL != pnpm ]]\\n' > "$PNPM_HOME/bin/pnpm"
chmod +x "$PNPM_HOME/bin/pnpm"
INSTALL
""")
        parts = ROOT / "scripts/bootstrap"
        code = (parts/"header").read_text() + "node_release=--lts\n" + (parts/"tools").read_text() + "echo done"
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
        self.stub("zsh", """if [[ $1 == -lic ]]; then
  echo "$HOME/.oh-my-zsh/custom" > "$4/custom"
  echo "0 0 0" > "$4/hooks"
  if grep -qs _linux_stuff_completions "$HOME/.zshrc"; then echo "1 1 1" > "$4/hooks"; fi
fi""")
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
            rc = (home / ".zshrc").read_text()
            self.assertEqual(rc.count("fnm env"), 1)
            self.assertEqual(rc.count("add-zsh-hook precmd _linux_stuff_completions"), 1)
            self.assertTrue((home / ".linux-stuff-path.sh").is_file())
            self.assertIn("linux-stuff-path.sh", (home / ".zshenv").read_text())
            self.assertEqual((home / ".nirc").read_text().count("defaultAgent=pnpm"), 1)

    def _profile_fixture(self):
        parts = ROOT / "scripts/bootstrap"
        home = self.dir / ".fnm home"
        (self.dir / ".bash_profile").touch()
        code = (parts / "header").read_text() + (parts / "profile").read_text()
        for _ in range(2):
            self.shell(code, FNM_DIR=str(home / "fnm"), PNPM_HOME=str(home / "pnpm"))
        for name in ("fnm/fnm", "fnm/aliases/default/bin/node", "pnpm/bin/pnpm", "pnpm/bin/ni"):
            tool = home / name
            tool.parent.mkdir(parents=True, exist_ok=True)
            tool.touch(mode=0o755)
        return home

    def test_profile_records_resolved_directories(self):
        home = self._profile_fixture()
        self.assertFalse((self.dir / ".profile").exists())
        for rc in (".bash_profile", ".zshenv", ".zprofile"):
            self.assertEqual((self.dir / rc).read_text().count("if [ -r"), 1)
        profile = (self.dir / ".linux-stuff-path.sh").read_text()
        self.assertIn(f'FNM_DIR="${{FNM_DIR:-{home / "fnm"}}}"', profile)
        self.assertIn(f'PNPM_HOME="${{PNPM_HOME:-{home / "pnpm"}}}"', profile)
        # Clean login shells with neither variable exported still find the tools.
        for shell in ("zsh", "bash"):
            result = run([shell, "-lc", 'command -v node; command -v pnpm; command -v ni'],
                         env={"HOME": str(self.dir), "PATH": "/usr/bin:/bin"},
                         text=True, capture_output=True)
            self.assertEqual(result.stdout.splitlines()[:2],
                             [str(home / "fnm/aliases/default/bin/node"), str(home / "pnpm/bin/pnpm")],
                             result.stderr)

    def test_delegated_zshrc_is_not_duplicated(self):
        parts = ROOT / "scripts/bootstrap"
        (self.dir / ".oh-my-zsh").mkdir()
        (self.dir / ".oh-my-zsh/oh-my-zsh.sh").touch()
        (self.dir / "config").write_text('omz() { :; }\n_fnm_autoload_hook() { :; }\n')
        rc = self.dir / ".zshrc"
        rc.write_text('source "$HOME/config"\n')
        self.stub("git", 'if [[ $1 == init ]]; then mkdir -p "$3/.git"; fi')
        self.shell("".join((parts / f).read_text() for f in ("header", "zsh", "env")))
        self.assertEqual(rc.read_text(), 'source "$HOME/config"\n')

    def test_unfinished_shell_setup_starts_over(self):
        omz = self.dir / ".oh-my-zsh"
        zshrc = self.dir / ".zshrc"
        zshrc.write_text("# mine")
        self.stub("zsh", 'echo "$HOME/.oh-my-zsh/custom" > "$4/custom"; echo "1 0 0" > "$4/hooks"')
        self.stub("git", """if [[ $1 == init ]]; then mkdir -p "$3/.git"; fi""")
        # Like zsh-in-docker: Oh My Zsh first, then the clones, .zshrc last.
        self.stub("curl", """cat > "$3" <<'INSTALL'
set -e
mkdir "$HOME/.oh-my-zsh"
touch "$HOME/.oh-my-zsh/oh-my-zsh.sh"
echo "# stock" > "$HOME/.zshrc"
[ "$FAIL" != clone ]
echo "# full" > "$HOME/.zshrc"
INSTALL""")
        parts = ROOT / "scripts/bootstrap"
        code = (parts/"header").read_text() + (parts/"zsh").read_text() + "\necho done"
        self.assertNotIn("done", self.shell(code, False, FAIL="clone"))
        self.shell(code, FAIL="")
        self.assertIn("# full", zshrc.read_text())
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
