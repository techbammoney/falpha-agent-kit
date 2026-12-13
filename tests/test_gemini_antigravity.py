"""The Gemini CLI extension (gemini-extension.json) and Antigravity plugin
(.antigravity-plugin/plugin.json + mcp_config.json) at the repo root, against the published
formats (geminicli.com/docs/extensions/reference, antigravity.google/docs/build-plugins, read
2026-12-01) and against the rest of this repo, so the packages cannot drift from server.json or
from the Claude plugin's skills. Run: python3 -m pytest -q tests
"""

import filecmp
import json
import pathlib
import re
import struct

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENDPOINT = json.loads((ROOT / "server.json").read_text())["remotes"][0]["url"]
GEMINI = json.loads((ROOT / "gemini-extension.json").read_text())
AGY = json.loads((ROOT / ".antigravity-plugin" / "plugin.json").read_text())
AGY_MCP = json.loads((ROOT / "mcp_config.json").read_text())
README_TOOLS = set(re.findall(r"^- \*\*(falpha_[a-z_]+)\*\*", (ROOT / "README.md").read_text(), re.M))

# Antigravity's plugin schema sets additionalProperties: false.
AGY_FIELDS = {"name", "displayName", "description", "version", "logo", "suggestedPrompts", "author",
              "disabled", "skills", "homepage", "repository", "license", "keywords", "extensions"}


def test_gemini_extension_points_at_the_hosted_endpoint():
    assert GEMINI["name"] == "falpha"
    assert re.fullmatch(r"\d+\.\d+\.\d+", GEMINI["version"])
    # `httpUrl` is deprecated in Gemini CLI 0.71 (`gemini extensions validate` warns).
    assert GEMINI["mcpServers"] == {"falpha": {"type": "http", "url": ENDPOINT}}


def test_antigravity_mcp_config_points_at_the_hosted_endpoint():
    # No `oauth` block: Antigravity discovers the authorization server and registers itself (DCR).
    assert AGY_MCP == {"mcpServers": {"falpha": {"serverUrl": ENDPOINT}}}


def test_antigravity_manifest_fields():
    assert set(AGY) <= AGY_FIELDS, set(AGY) - AGY_FIELDS
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", AGY["name"])
    assert AGY["version"] == GEMINI["version"]
    assert AGY["author"]["url"].startswith("https://")
    assert 1 <= len(AGY["suggestedPrompts"]) <= 3
    assert all(p.strip() for p in AGY["suggestedPrompts"])


def test_both_listings_carry_a_description():
    # The gallery card (Gemini CLI) and the Marketplace listing (Antigravity) are built from these.
    assert GEMINI["description"].strip() and AGY["description"].strip()


def test_antigravity_logo_is_bundled_and_big_enough():
    logo = ROOT / AGY["logo"]
    # The Marketplace bundle drops any path with a part starting with "." (agy plugin validate).
    assert not any(part.startswith(".") for part in pathlib.PurePosixPath(AGY["logo"]).parts)
    head = logo.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", head[16:24])
    assert width == height >= 128


def test_root_skills_mirror_the_claude_plugin_skills():
    # Gemini CLI and Antigravity read skills/ at the repo root; plugin/skills is the source.
    names = sorted(p.name for p in (ROOT / "plugin" / "skills").iterdir() if p.is_dir())
    assert names == sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir())
    for name in names:
        a, b = ROOT / "plugin" / "skills" / name / "SKILL.md", ROOT / "skills" / name / "SKILL.md"
        assert filecmp.cmp(a, b, shallow=False), f"{b} differs; run: cp -R plugin/skills/. skills/"


def test_skills_name_only_live_tools():
    assert len(README_TOOLS) >= 17
    for skill in (ROOT / "skills").glob("*/SKILL.md"):
        for tool in set(re.findall(r"falpha_[a-z_]+", skill.read_text())):
            assert tool in README_TOOLS, f"{skill.parent.name} names {tool}, which the server does not list"
