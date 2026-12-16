#!/usr/bin/env python3
"""Compute transparent 0-100 fit scores for postings against a candidate profile.

Usage: python3 match.py

Reads: data/profile.json, data/postings.json
Writes: data/matches.json

Scoring:
  50% - skill-keyword overlap between profile.skills and posting title+description tokens
  30% - whether any past job title in the profile appears in the posting title
  20% - location/remote match against profile.preferences
"""

import json
import os
import re
import sys
from datetime import datetime, timezone


def load_json(path: str) -> dict | list:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: object) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will", "would",
        "could", "should", "may", "might", "can", "shall", "you", "your",
        "we", "our", "they", "their", "this", "that", "these", "those",
        "it", "its", "not", "no", "if", "as", "about", "into", "than",
    }
    return {t for t in tokens if t not in stopwords and len(t) > 1}


def skill_keyword_score(profile_skills: list[str], posting_text: str) -> float:
    if not profile_skills:
        return 0.0

    posting_tokens = tokenize(posting_text)
    matched_skills = []

    for skill in profile_skills:
        skill_lower = skill.lower().strip()
        # Direct token match
        if any(skill_token in posting_tokens for skill_token in tokenize(skill_lower)):
            matched_skills.append(skill)
            continue
        # Multi-word skill: check if whole phrase appears
        if " " in skill_lower and skill_lower in posting_text.lower():
            matched_skills.append(skill)
            continue

    coverage = len(matched_skills) / len(profile_skills)
    return round(coverage * 100.0, 1), matched_skills


def title_overlap_score(profile_titles: list[str], posting_title: str) -> float:
    if not profile_titles:
        return 0.0

    posting_tokens = tokenize(posting_title)
    for title in profile_titles:
        title_tokens = tokenize(title)
        if title_tokens and title_tokens.issubset(posting_tokens):
            return 100.0

    for title in profile_titles:
        title_tokens = tokenize(title)
        if title_tokens:
            overlap = len(title_tokens & posting_tokens) / len(title_tokens)
            if overlap >= 0.5:
                return round(overlap * 100.0, 1)

    return 0.0


def location_remote_score(profile_prefs: dict, posting_location: str, posting_text: str) -> float:
    score = 0.0

    desired_locations = [loc.lower().strip() for loc in profile_prefs.get("locations", [])]
    posting_location_lower = posting_location.lower().strip()
    posting_text_lower = posting_text.lower()

    # Remote match
    if profile_prefs.get("remote_ok", False):
        remote_keywords = ["remote", "work from home", "wfh", "anywhere", "distributed"]
        if any(kw in posting_location_lower for kw in remote_keywords):
            score = 100.0
        elif any(kw in posting_text_lower for kw in remote_keywords):
            score = 80.0
        elif "remote" in posting_title_hint(posting_text_lower):
            score = 60.0
        else:
            score = 0.0

    # Location match
    if desired_locations and score < 100.0:
        for loc in desired_locations:
            if loc and loc in posting_location_lower:
                score += 50.0
                break
        else:
            for loc in desired_locations:
                if loc and loc in posting_text_lower:
                    score += 30.0
                    break

    if not desired_locations and not profile_prefs.get("remote_ok", False):
        score = 50.0  # No preference specified; neutral

    return min(score, 100.0)


def posting_title_hint(text: str) -> str:
    return text


def main() -> None:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    profile_path = os.path.join(base_dir, "data", "profile.json")
    postings_path = os.path.join(base_dir, "data", "postings.json")
    matches_path = os.path.join(base_dir, "data", "matches.json")

    if not os.path.exists(profile_path):
        print("ERROR: data/profile.json not found. Run profile-builder first.", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(postings_path):
        print("ERROR: data/postings.json not found. Run job-scout first.", file=sys.stderr)
        sys.exit(1)

    profile = load_json(profile_path)
    postings_dict = load_json(postings_path)

    profile_skills = profile.get("skills", [])
    profile_titles = [exp.get("title", "") for exp in profile.get("experience", [])]
    profile_prefs = profile.get("preferences", {})

    now = datetime.now(timezone.utc).isoformat()

    results = []
    for posting_id, posting in postings_dict.items():
        title = posting.get("title", "")
        description = posting.get("description_html", "")
        location = posting.get("location", "")
        posting_text = f"{title} {description}"

        skill_score, matched_skills = skill_keyword_score(profile_skills, posting_text)
        title_score = title_overlap_score(profile_titles, title)
        location_score = location_remote_score(profile_prefs, location, posting_text)

        overall = round(
            (skill_score * 0.50) + (title_score * 0.30) + (location_score * 0.20), 1
        )

        results.append({
            "posting_id": posting_id,
            "company": posting.get("company", ""),
            "title": title,
            "url": posting.get("url", ""),
            "score": overall,
            "score_breakdown": {
                "skill_keyword": skill_score,
                "title_overlap": title_score,
                "location_remote": location_score,
            },
            "matched_skills": matched_skills,
            "computed_at": now,
        })

    results.sort(key=lambda r: r["score"], reverse=True)

    # Preserve any existing flags
    existing_matches = {}
    if os.path.exists(matches_path):
        try:
            existing_list = load_json(matches_path)
            for m in existing_list:
                if "flag" in m:
                    existing_matches[m["posting_id"]] = m["flag"]
        except (json.JSONDecodeError, KeyError):
            pass

    for result in results:
        if result["posting_id"] in existing_matches:
            result["flag"] = existing_matches[result["posting_id"]]

    save_json(matches_path, results)
    print(f"Wrote {len(results)} matches to data/matches.json")


if __name__ == "__main__":
    main()
