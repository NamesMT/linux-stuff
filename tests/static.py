"""Text-only checks. Nothing here runs an installer, so it is safe on any machine."""
from pathlib import Path
import re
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
        # Only this run's own temporary tags may ever be deleted.
        script = (ROOT / ".github/scripts/unstage.sh").read_text()
        self.assertEqual(re.findall(r"/tags/(\S+)/", script), ["ci-$RUN-$name"])

    def test_floating_tags_wait_for_npm_latest(self):
        scripts = ROOT / ".github/scripts"
        self.assertIn("dist-tags", (scripts / "newest.sh").read_text())
        for name in ("version.sh", "promote.sh"):
            self.assertIn("newest.sh", (scripts / name).read_text())
            self.assertNotIn("sort -V", (scripts / name).read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
