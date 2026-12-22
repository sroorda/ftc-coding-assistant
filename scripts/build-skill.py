#!/usr/bin/env python3
"""Build every FTC tutor package from the course files.

Usage: python3 scripts/build-skill.py
Needs the ftc-hardware-lab repository checked out next to this one.
Writes:
  build/ftc-java-tutor.zip         skill for tools that support Agent Skills
  build/ftc-java-tutor-plugin.zip  the same skill as a Claude and ChatGPT plugin
  AI_TUTOR.md                      web page opened by the copy-and-paste prompt
"""
import json
import posixpath
import re
import shutil
import sys
import zipfile
from pathlib import Path

NAME = "ftc-java-tutor"
VERSION = "0.1.0"  # raise this for every plugin release
ROOT = Path(__file__).resolve().parent.parent
SDK = (ROOT.parent / "ftc-hardware-lab/FtcRobotController/src/main/java/org"
       "/firstinspires/ftc/robotcontroller/external/samples")
REPO = "https://github.com/sroorda/ftc-coding-assistant"
URL = REPO + "/blob/main/"
RAW = "https://raw.githubusercontent.com/sroorda/ftc-coding-assistant/main/"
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


def make_zip(archive, files):
    """Write {name in zip: bytes}, readable on every platform."""
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data)
    print(f"Built {archive} ({len(files)} files, {archive.stat().st_size // 1024} KB)")


def build_plugin(skill_files):
    manifest = {
        "name": NAME,
        "version": VERSION,
        "description": "Patient Java tutor for high-school FIRST Tech Challenge teams, "
                       "with lessons from first program to autonomous.",
        "author": {"name": "Stephan Roorda"},
        "homepage": REPO,
        "repository": REPO,
    }
    openai = dict(manifest, skills="./skills/")
    files = {f"skills/{name}": data for name, data in skill_files.items()}
    files[".claude-plugin/plugin.json"] = json.dumps(manifest, indent=2).encode()
    files[".codex-plugin/plugin.json"] = json.dumps(openai, indent=2).encode()
    files["README.md"] = (
        f"# FTC Java Tutor\n\n{manifest['description']}\n\n"
        "After installing, start a new chat and ask about a lesson, such as "
        f"\"Help me with Lesson 1.3.\"\n\nCourse and updates: {REPO}\n").encode()
    make_zip(OUT.parent / f"{NAME}-plugin.zip", files)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "references").mkdir(parents=True)
    index, statuses, pages = [], [], []

    for level, slug in LEVELS.items():
        rel = f"levels/{slug}.md"
        page = course_page(rel)
        # Lesson files are opened one at a time, so each carries the level status.
        status = re.search(r"^> \*\*.*(?:\n>.*)*", page, re.M)
        note = status.group(0) if status else "> **Status:** Ready. No robot hardware needed."
        statuses.append(f"- **Level {level}:** "
                        + re.sub(r"\s*\n> ?", " ", note[2:]).replace("**", ""))
        pages += [f"**{title(page)}**", "", f"- [Level {level} overview]({RAW}{rel})"]
        name = f"level-{level}-overview.md"
        write(name, rel, page)
        index += [f"**Level {level}**", "", f"- `references/{name}`: {title(page)}"]

        folder = "lessons" if level == 1 else f"level-{level}"
        for lesson in sorted(p for p in (ROOT / folder).iterdir() if p.is_dir()):
            number, topic = lesson.name.split("-", 1)
            rel = f"{folder}/{lesson.name}/README.md"
            body = course_page(rel)
            pages.append(f"- [{title(body)}]({RAW}{rel})")
            for java in sorted(lesson.rglob("*.java")):
                pages.append(f"  - [{java.name}]({RAW}{java.relative_to(ROOT).as_posix()})")
                body += (f"\n\n## Starter code: `{java.relative_to(ROOT).as_posix()}`\n\n"
                         f"```java\n{read(java).rstrip()}\n```\n")
            name = f"{level}.{int(number)}-{topic}.md"
            write(name, rel, body, note)
            index.append(f"- `references/{name}`: {title(body)}")
        index.append("")
        pages.append("")

    pages += ["**Setup and workflow guides**", ""]
    index += ["**Setup, workflow, and course guides**", ""]
    for rel in GUIDES:
        page = course_page(rel)
        pages.append(f"- [{title(page)}]({RAW}{rel})")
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

    rules = read(ROOT / "claude-project/STUDENT_TUTOR_INSTRUCTIONS.md").rstrip()

    def fill(template, **parts):
        text = read(ROOT / "tutor-skill" / template)
        for key, value in dict(parts, RULES=rules).items():
            text = text.replace("{{" + key + "}}", value)
        return text.rstrip() + "\n"

    (OUT / "SKILL.md").write_text(
        fill("SKILL.template.md", INDEX="\n".join(index)), encoding="utf-8")
    (ROOT / "AI_TUTOR.md").write_text(
        fill("AI_TUTOR.template.md", STATUS="\n".join(statuses), PAGES="\n".join(pages)),
        encoding="utf-8")

    skill_files = {p.relative_to(OUT.parent).as_posix(): p.read_bytes()
                   for p in OUT.rglob("*") if p.is_file()}
    make_zip(OUT.parent / f"{NAME}.zip", skill_files)
    build_plugin(skill_files)


if __name__ == "__main__":
    main()
