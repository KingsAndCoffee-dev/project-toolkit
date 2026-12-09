# UI rules: remove the slop

Nothing should look generic or machine made. Check every screen before it ships.
`tools/ui_check.py` catches the rules marked **(checked)**; a person has to judge the rest.

## Remove
- Pill-shaped buttons, chips and badges. Fully round only dots and avatars. **(checked)**
- Decorative or default gradients. **(checked)**
- Emoji used as icons. **(checked)**
- Filler marketing copy ("Supercharge your workflow"). Say what the control does. **(checked)**
- A card around every section. Use space and a hairline instead.
- Status labels nobody needs, such as a permanent "Online".
- Accidental text wraps and single orphaned words.

## Keep consistent
- Colors come from named tokens, not one-off values. **(checked)**
- Pick a short corner radius scale and stay on it. **(checked when you set one)**
- At most two typefaces, each with one job.
- One shared component for each pattern: button, toggle, row, dialog.
- Navigation shows the selection one way, not with both a fill and an outline.

## Keep usable
- Layouts hold up narrow, resized and full screen. Look at all three.
- Respect reduced motion. **(checked)**
- Never remove a focus outline without giving a visible replacement. **(checked)**
- Destructive actions ask first, with the same dialog everywhere.
- A disabled item says why, in a few words.
