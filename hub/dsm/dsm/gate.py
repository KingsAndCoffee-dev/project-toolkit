"""What a lead may do after Go without asking, what waits for the person's press, and what is always refused.

judge() answers "allow", "ask", "deny" or "" (nothing to say: the program's own permission mode decides).
It reads commands conservatively: git and gh run unasked only in the plain forms listed here (pushing,
pull requests and issues are not among them: the person presses for each); anything chained,
disguised or unknown asks. It reads names, so it is not a wall: a script the lead writes and runs is not seen inside.
"""
from __future__ import annotations

import json
import os
import re
import shlex
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import helpers

READERS = ("Read", "Glob", "Grep")
WRITERS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
RUNS_LATER = (".git", ".claude", ".mcp.json", ".team")  # files in these can make something run afterwards

_SECRET_WORDS = re.compile(r"gh\s+auth\s+token|gh\s+auth\s+status\b.*(--show-token|\s-t\b)|git\s+credential|gh_token|github_token|"
                           r"gh\s+config\s+get\s.*token|gh(\s+|%20)cli/hosts|config/gh/|\.git-credentials|\.ssh/id_", re.I)
_DISGUISED = re.compile(r"base64|-encodedcommand|\s-(e|enc)\s+[a-z0-9+/=]{16,}|\beval\b|\biex\b|invoke-expression|"
                        r"\b(bash|sh|zsh|cmd|powershell|pwsh)(\.exe)?\b[^|;&]*\s(-c|/c|-command)\b|"
                        r"\|\s*(sh|bash|zsh|iex|pwsh|powershell|cmd)\b|(^|[;&|])\s*&?\s*\$", re.I)
_INSTALLS = re.compile(r"\b(npm|pnpm|yarn|bun)(\.cmd)?\s+(-\S+\s+)*(install|i|add|ci|update|upgrade|link|exec|dlx|create)\b|"
                       r"^\s*yarn\s*$|\b(npx|bunx|uvx|pipx)\b|\bpip3?(\.exe)?\s+(-\S+\s+)*(install|download|wheel)\b|-m\s+pip\b|"
                       r"\buv\s+(add|pip|tool|sync)\b|\b(winget|choco|scoop|brew|apt|apt-get)\s+(-\S+\s+)*(install|upgrade|add)\b|"
                       r"\b(cargo|gem)\s+(install|add)\b|\bgo\s+(install|get)\b|\bdotnet\s+(add|tool)\b|\binstall-(module|package)\b", re.I)
_PUBLISHES = re.compile(r"\b(npm|pnpm|yarn|bun|cargo|dotnet)\b[^|;&]*\b(publish|deploy|release)\b|\btwine\b[^|;&]*\bupload\b|"
                        r"\bgem\s+push\b|\bdocker\s+push\b|\bvercel\b|\bnetlify\b[^|;&]*\bdeploy\b|\bfirebase\b[^|;&]*\bdeploy\b", re.I)
_REMOTE = re.compile(r"(^|[\s;&|])(ssh|scp|sftp|ssh-keygen|ssh-add|ssh-copy-id)(\.exe)?(\s|$)|(api\.)?github\.com", re.I)
_GIT = re.compile(r"\b(git|gh)\b", re.I)
_SENSITIVE = re.compile(r"(^|/)(\.env[^/]*|\.ssh|id_(rsa|ed25519|ecdsa)[^/]*|[^/]*credentials[^/]*|secrets?(\.[^/]*)?|token)$|"
                        r"\.(pem|key|pfx|p12)$", re.I)
_REF = r"[A-Za-z0-9_][A-Za-z0-9._/-]*"


def _spec(flags: str = "", values: str = "") -> tuple:
    return set(flags.split()), set(values.split())


GIT = {
    "status": _spec("-s --short -b --branch -sb --porcelain --porcelain=v1 --porcelain=v2 -u -uall -uno --untracked-files=all --ignored --long"),
    "log": _spec("--oneline --stat --graph --all --decorate -p --patch --name-only --name-status --follow --reverse --no-merges "
                 "--merges --short --abbrev-commit --first-parent", "-n --max-count --since --until --author --grep --format --pretty --date"),
    "diff": _spec("--stat --name-only --name-status --cached --staged --check --shortstat --summary --no-color --word-diff -p", "--unified"),
    "add": _spec("-A --all -u --update -n --dry-run -v --verbose -N"),
    "commit": _spec("-a --all --amend --no-edit --allow-empty -q --quiet -s --signoff -v", "-m -am --message"),
    "branch": _spec("-a -r -v -vv -av --all --list --show-current -d --delete -m --move --merged --no-merged", "-u --set-upstream-to --contains"),
    "checkout": _spec("-q --quiet", "-b"),
    "fetch": _spec("-p --prune --all --tags -q --quiet -v --verbose --dry-run"),
    "pull": _spec("--ff-only --rebase --no-rebase --ff --no-ff -q --quiet -v --verbose --prune"),
}
_LOOK = "--json --jq -q --limit -L --state -s --author --label --assignee --branch -b --repo -R --search --workflow -w --job"
_LOOK_FLAGS = "--comments --log --log-failed --exit-status --name-only --patch"
GH = {
    ("repo", "view"): _spec(_LOOK_FLAGS, _LOOK), ("repo", "list"): _spec(_LOOK_FLAGS, _LOOK + " --visibility --language"),
    ("repo", "clone"): _spec(),
    **{("pr", verb): _spec(_LOOK_FLAGS, _LOOK) for verb in ("view", "list", "diff", "status", "checks")},
    **{("issue", verb): _spec(_LOOK_FLAGS, _LOOK) for verb in ("view", "list", "status")},
    **{("run", verb): _spec(_LOOK_FLAGS, _LOOK) for verb in ("view", "list", "watch")},
}


def _parse(words: List[str], spec: tuple, numbers: bool = False) -> Optional[List[str]]:
    """The words that are not flags, or None if any flag is not on the list."""
    flags, values = spec
    left, rest = [], list(words)
    while rest:
        word = rest.pop(0)
        if word == "--":
            return left + rest
        if not word.startswith("-"):
            left.append(word)
        elif word in flags or (numbers and re.fullmatch(r"-(n|U)?\d+", word)):
            continue
        elif word in values:
            if not rest:
                return None
            rest.pop(0)
        elif not (word.startswith("--") and "=" in word and word.split("=", 1)[0] in values
                  or word.startswith("-m") and "-m" in values and len(word) > 2):
            return None
    return left


def _inside_name(word: str) -> bool:
    """A path or revision that cannot point outside the folder."""
    return word.isascii() and word[:1] not in ("/", "~", "-", "") and ":" not in word and ".." not in word.split("/")


def _git(words: List[str], folder: Path) -> bool:
    """True only for the plain forms that are safe to run without asking."""
    if not words or words[0] not in GIT:
        return False
    verb = words[0]
    left = _parse(words[1:], GIT[verb], numbers=verb in ("log", "diff"))
    if left is None:
        return False
    if verb in ("status", "log", "diff"):
        return all(map(_inside_name, left))
    if verb == "add":
        return all(_inside_name(w) and not _SENSITIVE.search(w) for w in left)
    if verb == "commit":
        return not left and any(w.startswith(("-m", "-am", "--message")) or w == "--no-edit" for w in words)
    if verb == "branch":
        return all(re.fullmatch(_REF, w) for w in left)
    if verb == "checkout":
        if "-b" in words:
            made = words[words.index("-b") + 1]
            return bool(re.fullmatch(_REF, made)) and len(left) <= 1 and all(re.fullmatch(_REF, w) for w in left)
        # a name that is also a file would throw that file's changes away
        return len(left) == 1 and bool(re.fullmatch(_REF, left[0])) and not (folder / left[0]).exists()
    # fetch and pull: only this project's own remote, and no "from:to", "+forced" or tag-like names
    if left and left[0] != "origin":
        return False
    names = left[1:]
    if verb != "fetch" and len(names) > 1:
        return False
    return all(re.fullmatch(_REF, w) and not re.match(r"v?\d+\.\d+|refs/", w) for w in names)


def _gh(words: List[str]) -> bool:
    spec = GH.get(tuple(words[:2]))
    if spec is None:
        return False
    left = _parse(words[2:], spec)
    if left is None:
        return False
    if words[:2] == ["repo", "clone"]:
        return 1 <= len(left) <= 2 and bool(re.fullmatch(r"(https://github\.com/)?[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)?", left[0])) \
            and all(map(_inside_name, left[1:]))
    return True


def _plain_words(command: str) -> Optional[List[str]]:
    """The words of one simple command, or None if it chains, expands or redirects anything."""
    if any(c in command for c in "$`\\\n\r") or re.search("[\u2018-\u201f]", command):
        return None
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split, lexer.commenters = True, ""
        words = list(lexer)
    except ValueError:
        return None
    return None if any(w and all(c in "();<>&|" for c in w) for w in words) else words


def _command(command: str, folder: Path, home: Path) -> Tuple[str, str]:
    bare = re.sub(r"[\"'`^]", "", command)
    forms = (bare.replace("\\", "/"), bare.replace("\\", ""))  # read both as a path and as a disguise
    port = "|".join({"8770", re.sub(r"\D", "", os.environ.get("DSM_PORT", "")) or "8770"})
    low = forms[0].lower()
    if (".dsm-orchestrator" in low or home.as_posix().lower() in low or re.search(r"run\.py\s+approve", low)
            or re.search(rf"(127\.0\.0\.1|localhost|\[::1\]|0\.0\.0\.0):({port})\b", low)):
        return "deny", "That is Lodestar's own folder, page or approvals. Only the person may use those."
    if any(_SECRET_WORDS.search(f) for f in forms):
        return "deny", "That would read or print a sign-in key, which a lead never does."
    words = _plain_words(command)  # one listed command: what its message says cannot run anything
    if words and words[0] in ("python", "python3", "py") and words[1:3] == ["-I", helpers.CLI] \
            and words[3:4] and words[3] in ("add", "run", "result", "done", "list") and helpers.ours(folder):
        return "allow", "The team board and its helpers."
    if words and (words[0] == "git" and _git(words[1:], folder) or words[0] == "gh" and _gh(words[1:])):
        return "allow", "An everyday git or GitHub command."
    for pattern, why in ((_DISGUISED, "Parts of this command are hidden or built while it runs."),
                         (_INSTALLS, "It installs or downloads software."), (_PUBLISHES, "It publishes something."),
                         (_REMOTE, "It reaches another computer or changes GitHub directly."),
                         (_GIT, "This git or GitHub command can be hard to undo or show things to others, or is not one plain command.")):
        if any(pattern.search(f) for f in forms):
            return "ask", why
    return "", ""


def _target(tool: str, given: Dict[str, Any], folder: Path) -> Optional[Path]:
    raw = given.get("file_path") or given.get("notebook_path") or given.get("path")
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(os.path.expanduser(raw))
    return (path if path.is_absolute() else folder / path).resolve()


def judge(tool: str, given: Any, folder: Path, home: Path) -> Tuple[str, str]:
    """("allow" | "ask" | "deny" | "", why) for one thing a lead wants to do after Go."""
    given = given if isinstance(given, dict) else {}
    folder, home = folder.resolve(), home.resolve()
    if isinstance(given.get("command"), str):
        return _command(given["command"], folder, home)
    if tool not in READERS + WRITERS:
        return "", ""
    path = _target(tool, given, folder)
    if path is None:
        return "", ""
    text = path.as_posix()
    if path.is_relative_to(home) or ".dsm-orchestrator" in path.parts:
        return "deny", "That is Lodestar's own folder."
    if re.search(r"/(GitHub CLI|\.config/gh)/|/\.git-credentials$|/\.ssh/", text, re.I):
        return "deny", "That file holds a sign-in key."
    if tool in READERS:
        return "", ""
    if not path.is_relative_to(folder):
        return "ask", "It changes a file outside the project folder."
    if any(part.lower() in RUNS_LATER for part in path.relative_to(folder).parts):
        return "ask", "Changing this file can make something run later without asking."
    return "", ""


def exact(tool: str, given: Dict[str, Any]) -> str:
    """The command or path itself, nothing shortened."""
    for name in ("command", "file_path", "notebook_path", "path", "url"):
        if isinstance(given.get(name), str) and given[name]:
            return given[name]
    return json.dumps(given, sort_keys=True)


def title(tool: str, given: Dict[str, Any], before_go: bool = False) -> str:
    if isinstance(given.get("command"), str):
        return "Run this command on your computer?"
    if tool in READERS:
        return "Read this, outside the project folder?" if before_go else "Read this?"
    if tool in WRITERS:
        return "Change this file?"
    return f"Use the tool {tool[:80]} like this?"


def key(tool: str, given: Dict[str, Any], folder: Path) -> str:
    """What "Always for this project" remembers: that exact command or path, nothing like it."""
    if isinstance(given.get("command"), str):
        return f"{tool}\n{given['command']}"
    path = _target(tool, given, folder.resolve()) if tool in READERS + WRITERS else None
    return f"{tool}\n{path if path and tool != 'Grep' else json.dumps(given, sort_keys=True)}"
