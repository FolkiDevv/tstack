"""Refresh review instructions only. Keep backups of any different local files."""
import argparse
import shutil
import tempfile
from pathlib import Path

SKILLS = ("review", "opus-review", "neon-loop", "neon-security-loop", "opus-loop",
          "opus-security-loop", "sol-loop", "council", "babysit-pr", "full-send", "full-stop")
FILES = [name + "/SKILL.md" for name in SKILLS] + ["review/references/policy.md"]
SOURCE = Path(__file__).resolve().parents[1] / "skills"


def install(root, check):
    if not root.is_dir():
        raise SystemExit(f"Missing skill root: {root}")
    backup = None
    changed = 0
    for name in FILES:
        src, dst = SOURCE / name, root / name
        if dst.is_file() and src.read_bytes() == dst.read_bytes():
            continue
        if check:
            raise SystemExit(f"Differs: {dst}")
        if dst.exists():
            if backup is None:
                backup = Path(tempfile.mkdtemp(prefix="review-backup-", dir=root.parent))
                print(f"Backup: {backup}")
            (backup / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, backup / name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as tmp:
            tmp.write(src.read_bytes())
        Path(tmp.name).replace(dst)
        changed += 1
    print(f"{root}: {len(FILES)} files, {changed} changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.roots:
        install(path.expanduser(), args.check)
