"""Draws the hub infographics as SVG. Run: python docs/hub/make_graphics.py"""
from html import escape
from pathlib import Path

OUT = Path(__file__).parent
BG, CARD, CREAM, MUTED = "#211712", "#33241c", "#f6ead9", "#c3ab93"
GOLD, MINT, ROSE, SKY = "#f0b35a", "#7fd1ae", "#f08a7a", "#86b8ef"
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


def text(x, y, words, size=16, fill=CREAM, anchor="start", bold=False):
    weight = " font-weight='700'" if bold else ""
    return (f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' text-anchor='{anchor}'{weight} {FONT}>"
            f"{escape(words)}</text>")


def box(x, y, w, h, fill=CARD, stroke="none", r=16):
    return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{r}' fill='{fill}' stroke='{stroke}' stroke-width='2'/>"


def save(name, height, label, parts):
    body = "".join(parts)
    (OUT / name).write_text(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 900 {height}' role='img' aria-label='{escape(label)}'>"
        f"{box(0, 0, 900, height, BG, r=24)}{body}</svg>\n", encoding="utf-8", newline="\n")


def cup(x, y):
    steam = "".join(
        f"<path d='M{x + dx} {y - 8} q-10 -14 0 -28 q10 -14 0 -28' fill='none' stroke='{MUTED}' stroke-width='4' "
        f"stroke-linecap='round' opacity='0.3'><animate attributeName='opacity' values='0.15;0.7;0.15' dur='3s' "
        f"begin='{i * 0.6}s' repeatCount='indefinite'/></path>" for i, dx in enumerate((22, 48, 74)))
    return (steam + box(x, y, 96, 72, GOLD, r=18)
            + f"<path d='M{x + 96} {y + 14} h10 a20 20 0 0 1 0 40 h-10' fill='none' stroke='{GOLD}' stroke-width='9'/>"
            + box(x - 12, y + 78, 126, 10, MUTED, r=5))


def scoreboard():
    tiles = [("80 → 98", "tools on the menu", GOLD), ("+23k", "lines added", MINT),
             ("151", "DSM tests pass", SKY), ("74", "ICM tests run", ROSE)]
    parts = [cup(60, 100), text(215, 90, "THE BIG BREW", 40, GOLD, bold=True),
             text(215, 122, "everything that brings the setup together, in one branch", 18, MUTED),
             text(215, 162, "13 local commits + uncommitted work, merged with 31 from GitHub", 16),
             text(215, 188, "DSM · ICM Actuator · local models · Orca", 16)]
    for i, (big, small, colour) in enumerate(tiles):
        x = 30 + i * 215
        parts += [box(x, 225, 195, 105, stroke=colour), text(x + 97, 277, big, 36, colour, "middle", True),
                  text(x + 97, 308, small, 15, MUTED, "middle")]
    save("scoreboard.svg", 355, "Scoreboard: 80 to 98 tools, about 23 thousand lines added, 151 DSM and 74 ICM tests",
         parts)


def ladder():
    steps = [("1  A script", "count, search, rename, check", "free", MINT),
             ("2  Local model", "drafts, summaries, look at a picture", "free", SKY),
             ("3  Cheaper helper", "a whole chunk of work", "a little", GOLD),
             ("4  Big paid model", "design, hard bugs, anything risky", "precious", ROSE)]
    parts = [text(30, 45, "THE CHEAPEST-CUP LADDER", 28, GOLD, bold=True),
             text(30, 72, "every job starts at the bottom and climbs only if it has to", 16, MUTED)]
    for i, (name, what, cost, colour) in enumerate(steps):
        y = 320 - i * 70
        x = 30 + i * 80
        parts += [box(x, y, 600, 58, stroke=colour), text(x + 20, y + 36, name, 20, colour, bold=True),
                  text(x + 225, y + 35, what, 15), box(x + 500, y + 13, 85, 32, colour, r=10),
                  text(x + 542, y + 34, cost, 14, BG, "middle", True)]
    save("ladder.svg", 400, "Cost ladder: script, local model, cheaper helper, big paid model", parts)


def before_after():
    rows = [("Where does a job go?", "a router suggests a model", "a queue and router run it"),
            ("Paid model jobs", "the chat runs them itself", "wait for your Approve click"),
            ("Second computer", "not used", "takes drafts and batch jobs"),
            ("Long files", "read by the paid model", "read by the free local model"),
            ("Dashboard", "toolkit window", "jobs, PCs, usage, project map"),
            ("Chores in plain words", "not included", "ICM Actuator, free"),
            ("New project", "init tool writes checks", "a wizard walks the setup steps")]
    parts = [text(30, 45, "BEFORE  vs  AFTER", 28, GOLD, bold=True),
             text(330, 80, "main", 18, ROSE, bold=True), text(610, 80, "dsm-hub", 18, MINT, bold=True)]
    for i, (topic, before, after) in enumerate(rows):
        y = 95 + i * 52
        parts += [box(20, y, 860, 44, r=10), text(36, y + 28, topic, 15, CREAM, bold=True),
                  text(330, y + 28, before, 15, MUTED), text(610, y + 28, after, 15, MINT)]
    save("before-after.svg", 480, "Table comparing main with the dsm-hub branch", parts)


def timeline():
    days = [("Dec 15–18", "ICM Actuator", "a tiny local model that runs safe chores", SKY),
            ("Dec 23", "DSM is born", "queue, router, approvals, second PC, one page", GOLD),
            ("Dec 23", "Toolkit meets DSM", "orchestrate tool, batch drafts, night report", MINT),
            ("Dec 25", "Toolkit first", "hooks push work to tools before models", ROSE),
            ("Dec 25", "Dashboard grows", "project map, tools tab, phone pings", SKY),
            ("Dec 28", "Orca + wizard", "agent screens and Start new project", GOLD),
            ("Dec 29", "The big brew", "all of it in one branch", MINT)]
    parts = [text(30, 45, "HOW IT BREWED", 28, GOLD, bold=True),
             f"<line x1='170' y1='75' x2='170' y2='{95 + 6 * 58}' stroke='{MUTED}' stroke-width='4'/>"]
    for i, (day, name, what, colour) in enumerate(days):
        y = 95 + i * 58
        parts += [f"<circle cx='170' cy='{y}' r='13' fill='{colour}'/>", text(140, y + 5, day, 15, MUTED, "end"),
                  text(200, y + 6, name, 19, colour, bold=True), text(420, y + 5, what, 15)]
    save("timeline.svg", 480, "Timeline from the ICM Actuator to the combined branch", parts)


if __name__ == "__main__":
    for draw in (scoreboard, ladder, before_after, timeline):
        draw()
