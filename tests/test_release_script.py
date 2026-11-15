"""Tests for scripts/release.py, the helper behind the release workflows."""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("release_script", Path(__file__).parent.parent / "scripts" / "release.py")
assert _spec and _spec.loader
release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release)


@pytest.mark.parametrize(
    ("messages", "level"),
    [
        (["chore: tidy", "docs: typo", "Merge pull request #3"], "patch"),
        (["fix: crash", "feat(cli): new command"], "minor"),
        (["feat!: drop inject"], "major"),
        (["fix(api)!: rename"], "major"),
        (["feat: x\n\nBREAKING CHANGE: y"], "major"),
        ([], "patch"),
    ],
)
def test_commit_level(messages, level):
    """The bump level follows the conventional-commit types."""
    assert release.commit_level(messages) == level


@pytest.mark.parametrize(
    ("current", "bump", "messages", "expected"),
    [
        # Merges on main while in a pre-release: next number, whatever the commits are.
        ("0.1.0a1", "auto", ["feat!: big"], "0.1.0a2"),
        ("0.1.0rc1", "auto", ["fix: x"], "0.1.0rc2"),
        # Merges on main from a stable version.
        ("0.1.0", "auto", ["chore: x"], "0.1.1"),
        ("0.1.1", "auto", ["feat: x"], "0.2.0"),
        ("0.2.3", "auto", ["feat!: x"], "0.3.0"),  # 0.x: breaking bumps minor
        ("1.2.3", "auto", ["feat!: x"], "2.0.0"),
        # Explicit bumps.
        ("0.1.0a2", "stable", [], "0.1.0"),
        ("0.9.1", "major", [], "1.0.0"),
        ("0.1.0a2", "minor", [], "0.2.0"),
        ("0.1.0a2", "beta", [], "0.1.0b1"),
        ("0.1.0b1", "rc", [], "0.1.0rc1"),
        # Pre-releases cut from a stable version target the next release.
        ("0.1.0", "alpha", ["feat: x"], "0.2.0a1"),
        ("1.0.0", "rc", ["fix: x"], "1.0.1rc1"),
    ],
)
def test_next_version(current, bump, messages, expected):
    """Each bump produces the expected next version."""
    assert release.next_version(current, bump, messages, set()) == expected


def test_next_version_skips_taken_prerelease_tags():
    """A pre-release never reuses a number that is already tagged."""
    assert release.next_version("0.1.0a2", "auto", [], {"0.1.0a3", "0.1.0a4"}) == "0.1.0a5"
    assert release.next_version("0.1.0", "alpha", ["feat: x"], {"0.2.0a1"}) == "0.2.0a2"


@pytest.mark.parametrize(
    ("current", "bump", "tags"),
    [
        ("0.1.0", "stable", set()),
        ("0.1.0b1", "alpha", set()),
        ("0.1.0", "patch", {"0.1.1"}),
        ("1.0", "auto", set()),
    ],
)
def test_next_version_errors(current, bump, tags):
    """Impossible bumps are rejected."""
    with pytest.raises(release.ReleaseError):
        release.next_version(current, bump, [], tags)


CHANGELOG = """# Changelog

## [0.1.0a2] - Unreleased

### Added

- Something.

## 0.1.0a1 - 2026-11-05 (not published)

- First.

[0.1.0a2]: https://github.com/ai-helpers/pyspokes/tree/main
"""


def test_stamp_changelog_dates_the_pending_section():
    """A section pre-named after the version only gets its date."""
    stamped = release.stamp_changelog(CHANGELOG, "0.1.0a2", "2026-12-01", None, [])
    assert "## [0.1.0a2] - 2026-12-01\n\n### Added" in stamped
    assert "Unreleased" not in stamped
    assert stamped.endswith("[0.1.0a2]: https://github.com/ai-helpers/pyspokes/tree/0.1.0a2\n")
    assert stamped.count("[0.1.0a2]:") == 1


def test_stamp_changelog_renames_the_pending_section():
    """The Unreleased section becomes the section of the version."""
    text = CHANGELOG.replace("[0.1.0a2] - Unreleased", "[Unreleased]").replace("[0.1.0a2]:", "[Unreleased]:")
    stamped = release.stamp_changelog(text, "0.2.0", "2026-12-01", "0.1.0", [])
    assert "## [0.2.0] - 2026-12-01\n" in stamped
    assert "[0.2.0]: https://github.com/ai-helpers/pyspokes/compare/0.1.0...0.2.0\n" in stamped
    assert "nreleased" not in stamped


def test_stamp_changelog_lists_commits_without_a_pending_section():
    """Without a pending section, the commit subjects are listed."""
    text = release.stamp_changelog(CHANGELOG, "0.1.0a2", "2026-12-01", None, [])
    stamped = release.stamp_changelog(text, "0.1.0a3", "2026-12-02", "0.1.0a2", ["fix: crash\n\ndetails", "chore: tidy"])
    assert "## [0.1.0a3] - 2026-12-02\n\n- fix: crash\n- chore: tidy\n\n## [0.1.0a2] - 2026-12-01" in stamped
    assert "[0.1.0a3]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a2...0.1.0a3\n\n[0.1.0a2]:" in stamped
