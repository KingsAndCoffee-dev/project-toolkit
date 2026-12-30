"""Draws the Lodestar infographics as SVG. Run: python docs/hub/make_lodestar_graphics.py"""
from make_graphics import CARD, CREAM, GOLD, MINT, MUTED, ROSE, SKY, box, save, text


def title(words, under):
    return [text(30, 46, words, 28, GOLD, bold=True), text(30, 74, under, 16, MUTED)]


def journey():
    steps = [("You type an idea", "or open a folder you already have", SKY),
             ("The free AI asks", "one question at a time, on your own computer", MINT),
             ("It picks a lead", "from current public benchmark results", GOLD),
             ("The lead plans", "read only: it plays the plan back to you", ROSE),
             ("You press Go", "one approval for work inside the folder", GOLD),
             ("The team builds", "tasks are shared out and checked", MINT),
             ("You watch and steer", "chat, preview, log, usage, Stop", SKY)]
    parts = title("FROM IDEA TO FINISHED", "one chat, start to end")
    for i, (name, what, colour) in enumerate(steps):
        y = 98 + i * 66
        parts += [box(70, y, 800, 52), f"<circle cx='40' cy='{y + 26}' r='17' fill='{colour}'/>",
                  text(40, y + 32, str(i + 1), 17, CARD, "middle", True),
                  text(90, y + 33, name, 19, colour, bold=True), text(330, y + 33, what, 16)]
        if i:
            parts.append(f"<line x1='40' y1='{y - 14}' x2='40' y2='{y + 9}' stroke='{MUTED}' stroke-width='3'/>")
    save("lodestar-journey.svg", 575, "Seven steps from an idea to a finished project", parts)


def team():
    parts = title("ONE LEAD, MANY HANDS", "everyone reads and writes the same TEAM.md")
    parts += [box(330, 100, 240, 76, stroke=GOLD), text(450, 134, "Lead", 24, GOLD, "middle", True),
              text(450, 160, "Claude, Codex or Antigravity", 14, MUTED, "middle")]
    hands = [("Codex", "writes code", SKY), ("Antigravity", "research, review, code", ROSE),
             ("Cheaper subagents", "searches, simple edits", MINT), ("Free local AI", "drafts and summaries", GOLD)]
    for i, (name, what, colour) in enumerate(hands):
        x = 30 + i * 215
        parts += [f"<line x1='450' y1='176' x2='{x + 97}' y2='236' stroke='{MUTED}' stroke-width='3'/>",
                  box(x, 236, 195, 78, stroke=colour), text(x + 97, 268, name, 17, colour, "middle", True),
                  text(x + 97, 295, what, 13, CREAM, "middle")]
    parts += [box(120, 350, 660, 56, stroke=MINT),
              text(450, 384, "TEAM.md  ·  who has which job and which files  ·  review  ·  next task", 16, MINT, "middle", True)]
    for i in range(4):
        parts.append(f"<line x1='{127 + i * 215}' y1='314' x2='{127 + i * 215}' y2='350' stroke='{MUTED}' "
                     f"stroke-width='3' stroke-dasharray='5 6'/>")
    parts.append(text(450, 438, "Two Codex or Antigravity helpers at once. When one finishes, it gets the next task.",
                      15, MUTED, "middle"))
    save("lodestar-team.svg", 465, "The lead shares jobs through TEAM.md", parts)


def safety():
    columns = [("Runs by itself", MINT, ["Edits in the project folder", "git status, diff, add, commit", "git fetch and pull",
                                         "Looking at GitHub"]),
               ("Asks you first", GOLD, ["Every push and pull request", "Force push and deleting", "Installing and publishing",
                                         "Anything outside the folder"]),
               ("Never", ROSE, ["Approving its own request", "Reading a sign-in key", "Touching Lodestar's files",
                                "Changing anything before Go"])]
    parts = title("WHAT NEEDS YOUR PRESS", "Allow once, Always for this project, or No")
    for i, (name, colour, rows) in enumerate(columns):
        x = 30 + i * 286
        parts += [box(x, 96, 268, 230, stroke=colour), text(x + 134, 130, name, 20, colour, "middle", True)]
        parts += [text(x + 18, 172 + j * 40, row, 15) for j, row in enumerate(rows)]
    parts.append(text(450, 362, "Command checks read names, not what a script does inside. They are a guard rail, not a wall.",
                      14, MUTED, "middle"))
    save("lodestar-safety.svg", 388, "What runs alone, what asks and what never happens", parts)


def computers():
    parts = title("TWO COMPUTERS, ONE DESK", "the second PC takes overflow and shows the same picture")
    for x, name, rows, colour in ((30, "Main PC", ["The Lodestar page on 127.0.0.1", "The queue and your approvals",
                                                   "The leads and their helpers", "Local models"], GOLD),
                                  (560, "Second PC", ["Extra free drafts", "Its own local models",
                                                      "A copy of the status screen", "Never approves anything"], SKY)):
        parts += [box(x, 98, 310, 210, stroke=colour), text(x + 155, 134, name, 21, colour, "middle", True)]
        parts += [text(x + 22, 174 + j * 36, row, 15) for j, row in enumerate(rows)]
    parts += [f"<line x1='340' y1='200' x2='560' y2='200' stroke='{MINT}' stroke-width='4' stroke-dasharray='10 8'>"
              f"<animate attributeName='stroke-dashoffset' from='36' to='0' dur='2s' repeatCount='indefinite'/></line>",
              text(450, 188, "SSH", 18, MINT, "middle", True), text(450, 228, "over your own network", 14, MUTED, "middle")]
    save("lodestar-computers.svg", 335, "The main PC and the second PC", parts)


if __name__ == "__main__":
    for draw in (journey, team, safety, computers):
        draw()
