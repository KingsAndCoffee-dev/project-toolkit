#!/usr/bin/env python3
"""HOUSE RULES: ask a project admin what a new collaborator may do, as yes/no questions on a GitHub issue.

CONTACTS: GitHub, through the `gh` CLI you are signed in with (Issues on your repo).

    python3 path/to/house_rules.py ask NEWUSER    opens the question list
    python3 path/to/house_rules.py read 12        shows the answers

Run from your project folder. Needs the GitHub CLI (gh). It records answers; it changes no permissions.
"""

from __future__ import annotations

import argparse
import json
import re

from called_it import gh

LABEL = "house-rules"
USER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
ANSWER = re.compile(r"(?<![\w.])([1-6])[\s.:)=-]{1,3}(yes|no)\b", re.IGNORECASE)
QUESTIONS = (
    ("Push straight to main?", "Small, tested changes skip review. ROUND TABLE still holds protected or big ones."),
    ("Approve other people's held changes?", "Their yes lets someone else's held change go in. Never their own."),
    ("Change dependencies, login, payment or database files?", "Mistakes here can break the app or expose data."),
    ("Delete files or branches?", "Deleted work can be hard to get back."),
    ("Publish releases or deploy?", "This reaches real users."),
    ("Let their AI agents claim and work on items?", "Agents use CALLED IT and follow the same limits as this person."),
)


def username(text: str) -> str:
    name = text.lstrip("@")
    if not USER.fullmatch(name):
        raise argparse.ArgumentTypeError("not a GitHub username")
    return name


def body(user: str) -> str:
    lines = [f"What may @{user} do in this project? A project admin replies in one comment, like:", "",
             "`1 yes, 2 no, 3 no, 4 no, 5 no, 6 yes`", "", "Unanswered means **no**.", ""]
    for number, (question, why) in enumerate(QUESTIONS, 1):
        lines += [f"**{number}. {question}** yes / no", f"<details><summary>Explain</summary>{why}</details>", ""]
    return "\n".join(lines + [f"<!-- house-rules:{user} -->"])


def is_admin(login: str) -> bool:
    return gh("api", f"repos/{{owner}}/{{repo}}/collaborators/{login}/permission", "--jq", ".permission").strip() == "admin"


def answers(issue: dict) -> dict[int, str]:
    """Only admins count, never the person being asked about. A later answer replaces an earlier one."""
    found = re.search(r"<!-- house-rules:([A-Za-z0-9-]+) -->", issue["body"])
    if not found or LABEL not in [label["name"] for label in issue["labels"]]:
        raise SystemExit("Status: fail: that issue is not a HOUSE RULES list")
    result = {number: "no (not answered)" for number in range(1, len(QUESTIONS) + 1)}
    admins: dict[str, bool] = {}
    for comment in issue["comments"]:
        login = comment["author"]["login"]
        if login.lower() == found[1].lower() or not ANSWER.search(comment["body"]):
            continue
        if login not in admins:
            admins[login] = is_admin(login)
        if admins[login]:
            for number, value in ANSWER.findall(comment["body"]):
                result[int(number)] = f"{value.lower()} (by {login})"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ask").add_argument("user", type=username)
    commands.add_parser("read").add_argument("number", type=int)
    args = parser.parse_args(argv)

    if args.command == "ask":
        gh("label", "create", LABEL, "--force", "--description", "What a collaborator may do")
        print(gh("issue", "create", "--title", f"House rules for {args.user}", "--body", body(args.user),
                 "--label", LABEL).strip())
    else:
        issue = json.loads(gh("issue", "view", str(args.number), "--json", "body,labels,comments"))
        for number, value in answers(issue).items():
            print(f"{number}. {QUESTIONS[number - 1][0]} {value}")
        print("Status: pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
