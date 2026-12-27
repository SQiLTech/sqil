"""Deterministic role, seniority, and technical skill classification for SQiL.

Keeps classification rules transparent, fast, and reproducible without relying
on opaque LLM calls during daily batch ingestion.
"""

import html
import re
from typing import Dict, List, Optional, Tuple


def clean_text(raw: str) -> str:
    """Strip HTML markup and normalize whitespace before running regex checks."""
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    without_tags = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", without_tags).strip()


class TaxonomyMatcher:
    """Compiles and applies taxonomy rules loaded from config.yaml."""

    def __init__(self, config: dict):
        self.exp_patterns: Dict[str, List[re.Pattern]] = {}
        for tier, patterns in config.get("experience_rules", {}).items():
            self.exp_patterns[tier] = [re.compile(p, re.IGNORECASE) for p in patterns]

        self.role_patterns: List[Tuple[str, List[re.Pattern]]] = []
        for entry in config.get("role_rules", []):
            compiled = [re.compile(p, re.IGNORECASE) for p in entry["patterns"]]
            self.role_patterns.append((entry["role"], compiled))

        self.skill_patterns: List[Tuple[str, str, re.Pattern]] = []
        for category, skill_map in config.get("skills", {}).items():
            for skill_name, pattern in skill_map.items():
                # Keep R case-sensitive so lowercase words never trigger false positives
                flags = 0 if skill_name == "R" else re.IGNORECASE
                self.skill_patterns.append((skill_name, category, re.compile(pattern, flags)))

    def classify_role(self, title: str) -> Optional[str]:
        """Map a raw job title to its canonical CS role, or None if outside scope."""
        cleaned = clean_text(title)
        for role_name, patterns in self.role_patterns:
            if any(p.search(cleaned) for p in patterns):
                return role_name
        return None

    def classify_experience(self, title: str, description: str = "") -> str:
        """Assign an experience tier using strict priority: internship -> senior -> junior -> mid_unspecified."""
        combined = f"{clean_text(title)} {clean_text(description)}"
        for tier in ("internship", "senior", "junior"):
            if any(p.search(combined) for p in self.exp_patterns.get(tier, [])):
                return tier
        return "mid_unspecified"

    def extract_skills(self, title: str, description: str = "") -> List[Tuple[str, str]]:
        """Return deduplicated (skill_name, category) pairs found in title or description."""
        combined = f"{clean_text(title)} {clean_text(description)}"
        matched: List[Tuple[str, str]] = []
        for skill_name, category, pattern in self.skill_patterns:
            if pattern.search(combined):
                matched.append((skill_name, category))
        return matched
