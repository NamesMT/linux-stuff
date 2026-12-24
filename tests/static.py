"""Fast checks. Nothing here runs an installer or reaches the network, so it is safe on any machine."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DISTROS = ("alpine", "arch")


def dockerfile(distro):
    return (ROOT / distro / f"{distro}-node.Dockerfile").read_text()


class Static(unittest.TestCase):
    def before(self, text, *parts):
        """Every part exists, in this order."""
        positions = [text.find(part) for part in parts]
        self.assertNotIn(-1, positions, parts[positions.index(-1)] if -1 in positions else "")
        self.assertEqual(positions, sorted(positions))

    def test_unfinished_shell_setup_is_not_skipped(self):
        for distro in ("alpine", "arch", "ubuntu"):
            with self.subTest(distro):
                text = (ROOT / distro / f"{distro}-node-dev.sh").read_text()
                self.before(text,
                            'if [[ -e $unfinished || ! -f $omz/oh-my-zsh.sh ]]; then',
                            'mv -T "$omz" "$omz.backup.$stamp"',
                            'cp -L "$HOME/.zshrc" "$HOME/.zshrc.backup.$stamp"',
                            'touch "$unfinished"',
                            'sh -c "$(cat "$tmp/zsh-in-docker.sh")"',
                            'test -f "$omz/oh-my-zsh.sh"',
                            'rm "$unfinished"')

    def test_pnpm_profile_has_a_real_home(self):
        # A literal $PNPM_HOME is empty in a clean login shell and puts "." on PATH.
        for distro in DISTROS:
            with self.subTest(distro):
                text = dockerfile(distro)
                self.assertNotIn('export PNPM_HOME="$PNPM_HOME"', text)
                self.assertRegex(text, r"""printf 'export PNPM_HOME="\$\{PNPM_HOME:-%s\}"[^']*' "\$PNPM_HOME" \\\n  > /etc/profile\.d/pnpm\.sh""")

    def test_shell_config_uses_an_installed_locale(self):
        fix = """sed -i "s/'en_US\\.UTF-8'/'C.UTF-8'/; /^export LANGUAGE=/d" "$HOME/.zshrc\""""
        for distro in DISTROS:
            with self.subTest(distro):
                self.before(dockerfile(distro), "-p zsh-autocomplete", fix, "FROM node AS node-aws")
        self.before((ROOT / "scripts/bootstrap/zsh").read_text(),
                    "-p zsh-autocomplete", "locale -a", fix, 'rm "$unfinished"')

    def test_node_base_tags_keep_receiving_updates(self):
        # node:lts-<distro release> stays published but frozen once upstream drops that release.
        for distro in DISTROS:
            with self.subTest(distro):
                text = dockerfile(distro)
                args = dict(re.findall(r"^ARG (\w+)=?(.*)$", text, re.M))
                tag = re.search(r"^FROM node:(\S+)", text, re.M)[1]
                tag = re.sub(r"\$\{(\w+)\}", lambda match: args[match[1]], tag)
                self.assertIn(tag, ("lts-alpine", "lts-slim"))

    def test_plugin_histories_are_dropped_in_the_layer_that_clones_them(self):
        for distro in DISTROS:
            with self.subTest(distro):
                text = dockerfile(distro)
                layer = text[text.index("RUN curl -fsSL -o /tmp/zsh-in-docker.sh"):].split("\n\n")[0]
                self.assertIn('rm -rf "$HOME"/.oh-my-zsh/custom/{plugins,themes}/*/.git', layer)

    def test_staging_tags_are_removed(self):
        workflow = (ROOT / ".github/workflows/images.yml").read_text()
        self.before(workflow, "name: Stage tested images", "promote.sh", "if: always()", "unstage.sh")
        # Never a published tag, nor one of a run that may still be going.
        now = datetime.now(timezone.utc)
        listed = [("ci-1-1-arch-node-amd64", 2), ("ci-2-1-arch-node-amd64", 0), ("arch-node", 2), ("arch-node_pnpm12.30.0", 2), ("ci-notes", 2)]
        listing = json.dumps({"results": [
            {"name": name, "last_updated": (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")}
            for name, days in listed
        ]})
        with tempfile.TemporaryDirectory() as tmp:
            curl = Path(tmp, "curl")
            curl.write_text("""#!/usr/bin/env bash
case "$*" in
  *auth/token*) cat > /dev/null; echo '{"access_token":"fake"}' ;;
  *DELETE*) echo "${@: -1}" >> "$DELETED"; printf 204 ;;
  *) printf '%s' "$LISTING" ;;
esac
""")
            curl.chmod(0o755)
            deleted = Path(tmp, "deleted")
            env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "LISTING": listing, "DELETED": str(deleted),
                   "GITHUB_REPOSITORY": "Owner/repo", "RUN": "3-1", "DOCKER_HUB_PAT": "fake"}
            subprocess.run(["bash", str(ROOT / ".github/scripts/unstage.sh")], env=env, check=True, stdout=subprocess.DEVNULL)
            tags = re.findall(r"/repositories/owner/repo/tags/(\S+)/", deleted.read_text())
        own = [tag for tag in tags if tag.startswith("ci-3-1-")]
        self.assertEqual(len(own), 12)
        self.assertEqual([tag for tag in tags if tag not in own], ["ci-1-1-arch-node-amd64"])

    def test_floating_tags_wait_for_npm_latest(self):
        scripts = ROOT / ".github/scripts"
        self.assertIn("dist-tags", (scripts / "newest.sh").read_text())
        for name in ("version.sh", "promote.sh"):
            self.assertIn("newest.sh", (scripts / name).read_text())
            self.assertNotIn("sort -V", (scripts / name).read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
