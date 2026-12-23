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


if __name__ == "__main__":
    unittest.main(verbosity=2)
