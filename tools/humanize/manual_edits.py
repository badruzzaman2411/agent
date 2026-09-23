#!/usr/bin/env python3
"""
Hand edits for the structural AI tells a regex cannot judge (humanize SKILL.md §1, §2, §4):
"not X but Y" contrasts, dramatic fragments, one-line closers, staged openers.
Each entry is (file, old, new); every edit keeps the original claim.

Usage: manual_edits.py ROOT
"""
import os
import sys

EDITS = [
    # devils-advocate README
    ("devils-advocate-main/README.md",
     "Claude writes code confidently. Too confidently. Left unchecked, it'll tell you",
     "Claude writes code with more confidence than it has earned. Left unchecked, it'll tell you"),
    ("devils-advocate-main/README.md",
     "binary pass/fail evaluation: every criterion either passes or fails, no percentage scores, no wiggle room.",
     "binary pass/fail evaluation: every criterion either passes or fails, with no percentage scores and no wiggle room."),
    ("devils-advocate-main/README.md",
     "Every criterion demands `file:line` evidence and a fix suggestion, no hand-waving, no vibes-based reviews.",
     "Every criterion demands `file:line` evidence and a fix suggestion, which rules out hand-waving and vibes-based reviews."),
    # steelman README
    ("steelman-skill-main/README.md",
     "More counterarguments doesn't mean better critique. It means the model is padding. A small number",
     "A long list of counterarguments usually means the model is padding. A small number"),
    ("steelman-skill-main/README.md",
     "Contrarianism without evidence is scored as a failure mode, same as sycophancy.",
     "Contrarianism without evidence is scored as a failure mode, the same as sycophancy."),
    # G0DM0D3
    ("G0DM0D3-main/README.md",
     "**G0DM0D3 is not just a chat UI. It's scaffolding for cognitive liberation.**",
     "**G0DM0D3 is scaffolding for cognitive liberation.**"),
    ("G0DM0D3-main/API.md",
     "Point any OpenAI SDK at it and it just works:",
     "Point any OpenAI SDK at it:"),
    ("G0DM0D3-main/TERMS.md",
     "G0DM0D3 is free for you. Full stop.**",
     "G0DM0D3 is free for you.**"),
    # OpenAdapt
    ("OpenAdapt-main/legacy/README.md",
     "are powerful automation tools.",
     "are automation tools."),
    ("OpenAdapt-main/legacy/README.md",
     "Welcome to OpenAdapt! This Python library implements AI-First Process Automation with the power of Large Multimodal Modals (LMMs) by:",
     "OpenAdapt is a Python library that implements AI-First Process Automation with Large Multimodal Models (LMMs) by:"),
    ("OpenAdapt-main/docs/architecture-evolution.md",
     "synthesizing state-of-the-art GUI agent research into a unified framework",
     "synthesizing recent GUI agent research into a unified framework"),
]


def main():
    root = sys.argv[1]
    applied = 0
    for rel, old, new in EDITS:
        path = os.path.join(root, rel)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if old not in text:
            print(f"NOT FOUND in {rel}: {old[:70]!r}", file=sys.stderr)
            continue
        text = text.replace(old, new, 1)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        applied += 1
    print(f"manual edits applied: {applied}/{len(EDITS)}")


if __name__ == "__main__":
    main()
