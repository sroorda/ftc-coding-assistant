#!/usr/bin/env python3
"""Build the shared FTC tutor skill (Agent Skills format) from the course files.

Usage: python3 scripts/build-skill.py
Needs the ftc-hardware-lab repository checked out next to this one.
Writes build/ftc-java-tutor/ and build/ftc-java-tutor.zip.
"""
import posixpath
import re
import shutil
import sys
import zipfile
from pathlib import Path

NAME = "ftc-java-tutor"
ROOT = Path(__file__).resolve().parent.parent
SDK = (ROOT.parent / "ftc-hardware-lab/FtcRobotController/src/main/java/org"
       "/firstinspires/ftc/robotcontroller/external/samples")
URL = "https://github.com/sroorda/ftc-coding-assistant/blob/main/"
OUT = ROOT / "build" / NAME

LEVELS = {
    1: "01-java-foundations",
    2: "02-hardware-lab",
    3: "03-robot-systems-and-teleop",
    4: "04-autonomous-motion",
    5: "05-nonblocking-robot-operations",
    6: "06-nonblocking-autonomous",
}
GUIDES = [
    "README.md", "GETTING_STARTED.md", "CURRICULUM.md", "PROGRAM_ROADMAP.md",
    "docs/student-workflow.md", "docs/java-compatibility.md",
    "docs/macos-setup.md", "docs/windows-setup.md", "docs/vscode-setup.md",
    "docs/level-2-setup.md", "docs/control-hub-connection.md",
    "docs/github-and-git-setup.md", "docs/hardware-lab-contract.md",
    "docs/robot-code-architecture.md", "docs/season-repository-workflow.md",
    "claude-project/EXTERNAL_RESOURCES.md",
]
SAMPLES = [
    "readme.md", "sample_conventions.md", "BasicOpMode_Linear.java",
    "BasicOpMode_Iterative.java", "BasicOmniOpMode_Linear.java",
    "ConceptTelemetry.java", "ConceptGamepadEdgeDetection.java",
    "SensorTouch.java", "SensorColor.java",
    "RobotAutoDriveByEncoder_Linear.java",
    "RobotTeleopMecanumFieldRelativeDrive.java",
    "externalhardware/RobotHardware.java",
]


def read(path):
    if not path.is_file():
        sys.exit(f"Missing required source file: {path}")
    return path.read_text(encoding="utf-8")


def course_page(rel):
    """Return a page with relative links pointing at the course on GitHub."""
    def fix(match):
        target = match.group(1)
        if re.match(r"[a-z]+:|#", target):
            return match.group(0)
        return f"]({URL}{posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))})"
    return re.sub(r"\]\(([^)\s]+)\)", fix, read(ROOT / rel))


def title(text):
    return re.search(r"^# (.+)$", text, re.M).group(1)


def write(name, source, body, note=""):
    header = f"> Source: `{source}`\n"
    if note:
        header += f">\n{note}\n"
    (OUT / "references" / name).write_text(header + "\n" + body.rstrip() + "\n",
                                          encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "references").mkdir(parents=True)
    index = []

    for level, slug in LEVELS.items():
        rel = f"levels/{slug}.md"
        page = course_page(rel)
        # Lesson files are opened one at a time, so each carries the level status.
        status = re.search(r"^> \*\*.*(?:\n>.*)*", page, re.M)
        note = status.group(0) if status else "> **Status:** Ready. No robot hardware needed."
        name = f"level-{level}-overview.md"
        write(name, rel, page)
        index += [f"**Level {level}**", "", f"- `references/{name}`: {title(page)}"]

        folder = "lessons" if level == 1 else f"level-{level}"
        for lesson in sorted(p for p in (ROOT / folder).iterdir() if p.is_dir()):
            number, topic = lesson.name.split("-", 1)
            rel = f"{folder}/{lesson.name}/README.md"
            body = course_page(rel)
            for java in sorted(lesson.rglob("*.java")):
                body += (f"\n\n## Starter code: `{java.relative_to(ROOT).as_posix()}`\n\n"
                         f"```java\n{read(java).rstrip()}\n```\n")
            name = f"{level}.{int(number)}-{topic}.md"
            write(name, rel, body, note)
            index.append(f"- `references/{name}`: {title(body)}")
        index.append("")

    index += ["**Setup, workflow, and course guides**", ""]
    for rel in GUIDES:
        page = course_page(rel)
        name = "guide-" + Path(rel).stem.lower().replace("_", "-") + ".md"
        write(name, rel, page)
        index.append(f"- `references/{name}`: {title(page)} (`{rel}`)")

    index += ["", "**FTC SDK 11.2.1 samples**", ""]
    for rel in SAMPLES:
        text = read(SDK / rel)
        if rel.endswith(".java"):
            text = f"```java\n{text.rstrip()}\n```"
        name = "sdk-" + Path(rel).stem + ".md"
        write(name, f"FTC-SDK-11.2.1/external/samples/{rel}", text)
        index.append(f"- `references/{name}`: `{rel}`")

    skill = read(ROOT / "tutor-skill/SKILL.template.md")
    skill = skill.replace("{{INDEX}}", "\n".join(index))
    skill = skill.replace(
        "{{RULES}}", read(ROOT / "claude-project/STUDENT_TUTOR_INSTRUCTIONS.md").rstrip())
    (OUT / "SKILL.md").write_text(skill.rstrip() + "\n", encoding="utf-8")

    archive = OUT.parent / f"{NAME}.zip"
    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(OUT.parent).as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16  # readable on every platform
            bundle.writestr(info, path.read_bytes())
    print(f"Built {archive} ({len(files)} files, {archive.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
