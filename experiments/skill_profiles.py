"""Render actual skill files for text-only ablations on the proof audit suite."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("v1", "v2", "v2-no-methods", "v2-core")
COMPARISON = ("baseline", "v1", "v2-core", "v2", "v2-no-methods")


def render(case, arm):
    family = case["family"]
    if arm not in ARMS:
        raise ValueError(arm)
    if arm == "v1":
        skill = "audit-formalization-fidelity" if family == "lean" else "audit-math-release"
        folder = ROOT / "skills" / skill
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        if family == "lean":
            text += "\n" + (folder / "references/fidelity-audit-checklist.md").read_text(encoding="utf-8")
        return text

    skill, module = {
        "lean": ("audit-formalization", "meaning"),
        "revision": ("review-research", "publication"),
    }.get(family, ("review-research", "argument"))
    folder = ROOT / "experiments/fixtures/rc2" / skill
    text = (folder / "SKILL.md.txt").read_text(encoding="utf-8")
    if arm == "v2-no-methods":
        before, remainder = text.split("## Methods\n")
        text = before + "## Evidence\n" + remainder.split("## Evidence\n")[1]
    if arm != "v2-core":
        text += "\n" + (folder / "references" / (module + ".md.txt")).read_text(encoding="utf-8")
    return text


def messages(case, arm):
    from .review import messages as base_messages
    prompt = base_messages(case, "baseline")
    guidance = render(case, arm) if arm != "baseline" else ""
    prompt[0]["content"] = (guidance + "\n\nThis is an offline benchmark. Use only the supplied material. "
                             "The following task and response format take priority over skill instructions. "
                             + prompt[0]["content"])
    return prompt
