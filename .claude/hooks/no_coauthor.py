"""PreToolUse hook: refuse a git commit whose message carries a Co-Authored-By trailer.

Reads the hook payload on stdin. The message is checked in the command text itself (-m, heredoc) and
in a file passed with -F / --file.
"""
import json
import re
import shlex
import sys
from pathlib import Path

TRAILER = re.compile(r"co-authored-by\s*:", re.I)
COMMIT = re.compile(r"\bgit\b[^|;&]*\b(commit|commit-tree)\b")


def native_path(p: str) -> Path:
    """'/c/Users/x' (Git Bash on Windows) -> 'C:/Users/x'; other paths unchanged."""
    m = re.match(r"^/([a-zA-Z])/(.*)", p)
    return Path(f"{m.group(1).upper()}:/{m.group(2)}") if m and sys.platform == "win32" else Path(p)


def message_files(command: str) -> list[Path]:
    try:
        words = shlex.split(command, posix=True)
    except ValueError:
        return []
    files = []
    for i, w in enumerate(words):
        if w in ("-F", "--file") and i + 1 < len(words):
            files.append(native_path(words[i + 1]))
        elif w.startswith("--file="):
            files.append(native_path(w.split("=", 1)[1]))
    return files


def has_trailer(command: str, cwd: str) -> bool:
    if TRAILER.search(command):
        return True
    for f in message_files(command):
        path = f if f.is_absolute() else Path(cwd or ".") / f
        try:
            if TRAILER.search(path.read_text(encoding="utf-8", errors="ignore")):
                return True
        except OSError:
            continue
    return False


def main():
    payload = json.load(sys.stdin)
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not COMMIT.search(command) or not has_trailer(command, payload.get("cwd", "")):
        return
    json.dump({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "This repository does not use Co-Authored-By trailers. "
                                    "Remove the line from the commit message and commit again.",
    }}, sys.stdout)


if __name__ == "__main__":
    main()
