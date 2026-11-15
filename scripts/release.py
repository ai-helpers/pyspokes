"""Release helper used by the GitHub Actions release workflows (standard library only).

Two commands, both run from the repository root:

    python scripts/release.py next-version --bump auto   # print the version to release next
    python scripts/release.py changelog 0.2.0            # stamp CHANGELOG.md for that version

Versions follow Semantic Versioning, written the way Python packaging (PEP 440) spells it:
``MAJOR.MINOR.PATCH`` with an optional ``aN`` / ``bN`` / ``rcN`` pre-release suffix, so
``0.1.0a2`` is semver's ``0.1.0-alpha.2``. Git tags are the bare version (no ``v`` prefix).
"""

import argparse
import datetime
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_URL = "https://github.com/ai-helpers/pyspokes"
PRE_KINDS = {"alpha": "a", "beta": "b", "rc": "rc"}
PRE_ORDER = ["a", "b", "rc"]
LEVELS = ["patch", "minor", "major"]
BUMPS = ["auto", *LEVELS[::-1], "stable", *PRE_KINDS]

VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+))?")
# "feat: ...", "fix(cli)!: ..." — the conventional-commit subject line.
SUBJECT_RE = re.compile(r"(?P<type>[a-zA-Z]+)(\([^)]*\))?(?P<breaking>!)?:\s")
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
UNRELEASED_HEADING_RE = re.compile(r"^## \[(?P<name>[^\]]+)\]( - Unreleased)?[ \t]*$", re.MULTILINE | re.IGNORECASE)


class ReleaseError(Exception):
    """A release cannot be computed from the requested bump."""


def parse_version(text: str) -> tuple[int, int, int, str | None, int]:
    """Split ``1.2.3rc4`` into ``(1, 2, 3, "rc", 4)``; the last two are ``(None, 0)`` for a stable version."""
    match = VERSION_RE.fullmatch(text.strip())
    if not match:
        raise ReleaseError(f"unsupported version {text!r}: expected MAJOR.MINOR.PATCH with an optional aN, bN or rcN suffix")
    major, minor, patch, kind, number = match.groups()
    return int(major), int(minor), int(patch), kind, int(number or 0)


def format_version(major: int, minor: int, patch: int, kind: str | None = None, number: int = 0) -> str:
    """Inverse of `parse_version`."""
    return f"{major}.{minor}.{patch}" + (f"{kind}{number}" if kind else "")


def commit_level(messages: list[str]) -> str:
    """Return the semver level (``major``, ``minor`` or ``patch``) called for by conventional-commit messages.

    A breaking change (``type!:`` or a ``BREAKING CHANGE:`` footer) is major, ``feat`` is minor and
    everything else (fix, chore, docs, unconventional messages...) is patch.
    """
    level = "patch"
    for message in messages:
        subject = SUBJECT_RE.match(message)
        if (subject and subject["breaking"]) or BREAKING_FOOTER_RE.search(message):
            return "major"
        if subject and subject["type"].lower() == "feat":
            level = "minor"
    return level


def bump_release(major: int, minor: int, patch: int, level: str) -> tuple[int, int, int]:
    """Increase the ``level`` component of a release and reset the lower ones."""
    if level == "major":
        return major + 1, 0, 0
    if level == "minor":
        return major, minor + 1, 0
    return major, minor, patch + 1


def next_version(current: str, bump: str, messages: list[str], tags: set[str]) -> str:
    """Compute the version that follows ``current``.

    ``bump`` is one of:

    - ``auto``: a pre-release moves to its next number (``0.1.0a1`` -> ``0.1.0a2``); a stable
      version is bumped by the level the commit ``messages`` call for (see `commit_level`). While
      the major version is 0, a breaking change bumps the minor version, so 1.0.0 is always a
      deliberate ``major`` bump.
    - ``major`` / ``minor`` / ``patch``: bump that component, whatever the commits say.
    - ``stable``: finalize a pre-release (``0.1.0rc2`` -> ``0.1.0``).
    - ``alpha`` / ``beta`` / ``rc``: the next pre-release of that kind. From a stable version, it
      is a pre-release of the version ``auto`` would produce (``0.1.0`` + feat -> ``0.2.0a1``).

    A pre-release whose tag is already in ``tags`` moves on to the next free number, so
    pre-releases cut from different branches never collide.
    """
    major, minor, patch, kind, number = parse_version(current)
    level = commit_level(messages)
    if level == "major" and major == 0:
        level = "minor"

    if bump == "auto":
        bump = "pre" if kind else level
    if bump in PRE_KINDS:
        wanted = PRE_KINDS[bump]
        if kind and PRE_ORDER.index(wanted) < PRE_ORDER.index(kind):
            raise ReleaseError(f"cannot go back from {current} to an earlier pre-release kind ({bump})")
        if not kind:
            major, minor, patch = bump_release(major, minor, patch, level)
        kind, number = wanted, (number if wanted == kind else 0)
        bump = "pre"

    if bump == "pre":
        number += 1
        while format_version(major, minor, patch, kind, number) in tags:
            number += 1
        return format_version(major, minor, patch, kind, number)

    if bump == "stable":
        if not kind:
            raise ReleaseError(f"{current} is already a stable version; use major, minor or patch")
    elif bump in LEVELS:
        major, minor, patch = bump_release(major, minor, patch, bump)
    else:
        raise ReleaseError(f"unknown bump {bump!r}")
    version = format_version(major, minor, patch)
    if version in tags:
        raise ReleaseError(f"tag {version} already exists")
    return version


def stamp_changelog(text: str, version: str, date: str, previous_tag: str | None, messages: list[str]) -> str:
    """Turn the pending section of the changelog into the section of ``version``.

    The pending section is the first one titled ``## [Unreleased]`` or ``## [<anything>] - Unreleased``.
    When there is none, a section listing the commit subjects is inserted above the latest release.
    The link reference of the version is (re)written at the bottom of the file.
    """
    heading = f"## [{version}] - {date}"
    stale_refs = {"unreleased", version.lower()}
    pending = next((m for m in UNRELEASED_HEADING_RE.finditer(text) if m["name"].lower() == "unreleased" or m[2]), None)
    if pending:
        stale_refs.add(pending["name"].lower())
        text = text[: pending.start()] + heading + text[pending.end() :]
    else:
        subjects = [message.strip().splitlines()[0] for message in messages if message.strip()]
        subjects = subjects or [f"No changes since {previous_tag}." if previous_tag else "No changes."]
        section = heading + "\n\n" + "".join(f"- {subject}\n" for subject in subjects) + "\n"
        first_section = re.search(r"^## ", text, re.MULTILINE)
        position = first_section.start() if first_section else len(text)
        text = text[:position] + section + text[position:]

    target = f"compare/{previous_tag}...{version}" if previous_tag else f"tree/{version}"
    ref_re = re.compile(r"^\[([^\]]+)\]: \S+[ \t]*\n?", re.MULTILINE)
    text = ref_re.sub(lambda m: "" if m[1].lower() in stale_refs else m[0], text)
    new_ref = f"[{version}]: {REPO_URL}/{target}\n"
    first_ref = ref_re.search(text)
    if first_ref:
        return text[: first_ref.start()] + new_ref + "\n" + text[first_ref.start() :]
    return text.rstrip("\n") + "\n\n" + new_ref


def git(*args: str) -> str:
    """Run a git command and return its standard output."""
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def last_tag() -> str | None:
    """Return the most recent version tag reachable from HEAD, if any."""
    result = subprocess.run(["git", "describe", "--tags", "--abbrev=0", "--match", "[0-9]*"], capture_output=True, text=True)
    return result.stdout.strip() or None


def commit_messages(since: str | None) -> list[str]:
    """Return the full messages of the non-merge commits made after the ``since`` tag (the whole history when None)."""
    output = git("log", "--no-merges", "--format=%B%x00", f"{since}..HEAD" if since else "HEAD")
    return [message.strip() for message in output.split("\x00") if message.strip()]


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    next_parser = commands.add_parser("next-version", help="print the version to release next")
    next_parser.add_argument("--bump", choices=BUMPS, default="auto")
    changelog_parser = commands.add_parser("changelog", help="stamp CHANGELOG.md for a version")
    changelog_parser.add_argument("version")
    args = parser.parse_args(argv)

    previous_tag = last_tag()
    messages = commit_messages(previous_tag)
    try:
        if args.command == "next-version":
            current = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
            print(next_version(current, args.bump, messages, set(git("tag", "--list").split())))
        else:
            changelog = Path("CHANGELOG.md")
            today = datetime.datetime.now(datetime.UTC).date().isoformat()
            changelog.write_text(stamp_changelog(changelog.read_text(), args.version, today, previous_tag, messages))
    except ReleaseError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
