"""Bundle the installers so curl | bash always executes a single revision."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
def render(path, parts):
    code = []
    for part in parts:
        if part == "remote":
            helper = (root / "scripts/git-remote-changer.sh").read_text()
            code.append("admin sh <<'REMOTE_HELPER'\n" + helper.rstrip() + "\nREMOTE_HELPER")
        elif part == "completions":
            hook = (root / "scripts/completions.zsh").read_text()
            code.append("""if ! grep -q '^_linux_stuff_completions()' "$HOME/.zshrc"; then
  cat >> "$HOME/.zshrc" <<'ZSH_HOOK'
""" + hook + """ZSH_HOOK
fi""")
        else:
            code.append((root / "scripts/bootstrap" / part).read_text().rstrip())
    # Keep child commands from consuming the rest of a piped installer.
    (root / path).write_text(code[0] + "\n{\n" + "\n\n".join(code[1:]) + "\n} </dev/null\n")

for distro in ("arch", "ubuntu", "alpine"):
    render(f"{distro}/{distro}-node-dev.sh", [
        "header", distro, "zsh", "completions", "musl" if distro == "alpine" else "fnm",
        "env", "tools", "remote", "finish",
    ])
render("alpine/scripts/install-fnm.sh", ["header", "musl", "env"])
