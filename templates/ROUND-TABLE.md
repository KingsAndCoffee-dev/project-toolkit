# ROUND TABLE: rules for people and agents sharing this project

Copy this file to your project's top folder and edit it. Changes to it are always held for review.

## Before you push

1. Claim your item: `python3 toolkit/tools/called_it.py claim 12 --as yourname`
2. Run your project's tests. A failure means do not push.
3. Run `python3 toolkit/tools/round_table.py`
4. `PUSH`: you may push to main. `HOLD`: push a new branch and open a pull request.
   Then wait for a person who did not write it.

Never force-push. An AI's review is advice; it does not count as the person's approval.

## Held for review

Always held, and not editable here: this file, AI instruction files, `.github/`, `toolkit/`, `gate.json`,
`.env` and key files, deleted files and binary files.

Also held in this project (one `- hold:` line each; `*` matches anything, folders included):

- hold: `package.json`
- hold: `*lock*`
- hold: `requirements*.txt`
- hold: `*auth*`
- hold: `*payment*`
- hold: `*migration*`

## Size limits

- max-files: 10
- max-lines: 300

These rules guide well-behaved collaborators. To enforce them, turn on branch protection on your code host.
