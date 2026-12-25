"""Publication contract for the optional infrastructure guides shipped with Garden."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from _skill_meta import metadata_value, parse_frontmatter, split_frontmatter  # noqa: E402

SKILLS = ROOT / "skills"
# Minimum shipped coverage. New providers can be added without editing a catalog.
OFFICIAL_HOSTS = {
    "kubernetes": "kubernetes.io",
    "aws": "docs.aws.amazon.com",
    "gcp": "cloud.google.com",
    "azure": "learn.microsoft.com",
    "oci": "docs.oracle.com",
    "digitalocean": "docs.digitalocean.com",
    "ibm": "cloud.ibm.com",
    "alibaba": "www.alibabacloud.com",
}


def test_provider_guides_can_be_selected_independently():
    """Nested entries have no Claude identity. Even prose references in a core
    router become mandatory dependencies, making a guide impossible to disable.
    """
    router = (SKILLS / "platform" / "SKILL.md").read_text(encoding="utf-8")
    assert "infrastructure" in router
    providers = {}
    labels = set()
    for path in sorted(SKILLS.rglob("SKILL.md")):
        text = path.read_text(encoding="utf-8")
        front, body = split_frontmatter(text)
        fm = parse_frontmatter(front)
        if metadata_value(fm, "capability") != "infrastructure":
            continue
        meta = fm["metadata"]
        key = meta["provider"]
        assert re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", key), path
        assert key not in providers, (providers.get(key), path)
        providers[key] = path
        assert path.parent.parent == SKILLS, path
        assert fm["name"] == f"wicked-garden-{path.parent.name}"
        assert meta["role"] == "module"
        assert fm["name"] not in router, path
        label = meta["label"]
        assert label == label.strip() and 1 <= len(label) <= 64 and label.isprintable(), path
        assert label.casefold() not in labels, path
        labels.add(label.casefold())
        url = urlsplit(meta["reference"])
        assert url.scheme == "https" and url.hostname and url.username is None, path
        if key in OFFICIAL_HOSTS:
            assert url.hostname == OFFICIAL_HOSTS[key]
        assert meta["reference"] in body
        assert len(text.encode("utf-8")) <= 4096, path
    assert set(OFFICIAL_HOSTS) <= providers.keys()


def test_guides_define_planning_and_authority_limits():
    """Each built-in guide must remain usable on a seat that sees only that guide."""
    for key in OFFICIAL_HOSTS:
        path = SKILLS / f"platform-setup-{key}" / "SKILL.md"
        _, body = split_frontmatter(path.read_text(encoding="utf-8"))
        words = " ".join(body.lower().split())
        for term in ("read-only", "kubeconfig", "new ", "connect", "single-node",
                     "admission", "networkpolicy", "pid limit", "local worker images",
                     "human administrator"):
            assert term in words, (path, term)
        if key == "kubernetes":
            assert "foreign namespace" in words and "preserve the controller" in words
            # A reachable API proves neither profile access nor workload isolation.
            inspection, review = words.split("**review the target in seats.**")
            assert "check context** is read-only" in inspection
            assert "does not connect the profile, create resources or run an isolation probe" in inspection
            assert "direct trusted https" in review and "shared local image store" in review
            assert "a chat reply cannot approve" in inspection
            assert "both modes can create missing profile resources" in review
            assert "download dependencies and build missing local worker images" in review
            assert "setup runs a temporary isolation probe" in review
            assert "saves the profile and its scoped credential only after the checks pass" in review
        else:
            assert "planning only" in words, path
