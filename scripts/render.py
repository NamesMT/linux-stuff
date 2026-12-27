"""Bundle the installers so curl | bash always executes a single revision."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
def render(path, parts):
    code = []
    for part in parts:
        if part == "remote":
            helper = (root / "scripts/git-remote-changer.sh").read_text()
            code.append("admin sh <<'REMOTE_HELPER'\n" + helper.rstrip() + "\nREMOTE_HELPER")
        elif part == "fsh":
            helper = (root / "scripts/install-fsh.sh").read_text().rstrip()
            code.append("""bash -s -- "$custom" <<'FSH_INSTALL'
""" + helper + """
FSH_INSTALL""")
        elif part == "interactive":
            hook = (root / "scripts/interactive.zsh").read_text()
            code.append("cat > \"$tmp/interactive.zsh\" <<'INTERACTIVE'\n" + hook + "INTERACTIVE")
        else:
            code.append((root / "scripts/bootstrap" / part).read_text().rstrip())
    # Keep child commands from consuming the rest of a piped installer.
    (root / path).write_text(code[0] + "\n{\n" + "\n\n".join(code[1:]) + "\n} </dev/null\n")

for distro in ("arch", "ubuntu", "alpine"):
    render(f"{distro}/{distro}-node-dev.sh", [
        "header", distro, "omz", "zsh", "autocomplete", "zasync", "fsh",
        *(["musl", "musl-lts"] if distro == "alpine" else ["fnm"]),
        "tools", "interactive", "profile", "remote", "finish",
    ])
render("alpine/scripts/install-fnm.sh", ["header", "musl", "interactive", "profile"])
