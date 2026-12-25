# UI rules: remove the slop

Nothing should look generic or machine made. Check every screen before it ships.
`tools/ui_check.py` catches the rules marked **(checked)**; a person has to judge the rest.

## Remove
- Pill-shaped buttons, chips and badges. Fully round only dots and avatars. **(checked)**
- Decorative or default gradients. **(checked)**
- Emoji used as icons. **(checked)**
- Filler marketing copy ("Supercharge your workflow"). Say what the control does. **(checked)**
- A card around every section. Use space and a hairline instead.
- A box inside a box. Keep filled rectangles for buttons people must notice. **(checked by `tools/box_map.cjs`)**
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

## Motion
- Stagger list rows slightly instead of showing them all at once.
- Open dropdowns in ~250ms.
- Make exit animations shorter than entrances.
- Start popovers at scale 0.95, not 0.
- Use ease-in-out for moving elements.
- No bounce on everyday UI; save springs for playful moments.
- Add subtle squash and stretch only on expressive, tactile elements.
- Use brief anticipation before big transitions or launches.
- Add subtle follow-through so motion settles naturally.
- Move floating elements along gentle arcs rather than rigid straight lines.
