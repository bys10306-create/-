"""Fix RTL visual-order text extracted from PDFs (reversed Arabic lines).

Each line is reversed back to logical order; embedded Latin/digit runs are
re-reversed so numbers like 120 stay intact. Not perfect typography, but
correct word order for retrieval.
"""
import os
import re

CURRICULUM_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "curriculum"
)

_LTR_RUN = re.compile(r"[A-Za-z0-9+./%=×÷^()\[\]{}<>_\-]+")


def fix_line(line: str) -> str:
    reversed_line = line[::-1]
    return _LTR_RUN.sub(lambda match: match.group(0)[::-1], reversed_line)


def main() -> None:
    for name in sorted(os.listdir(CURRICULUM_DIR)):
        if not name.endswith(".txt"):
            continue
        path = os.path.join(CURRICULUM_DIR, name)
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        fixed = [fix_line(line) if line.strip() else line for line in lines]
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(fixed))
        print(f"[+] fixed {name} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
