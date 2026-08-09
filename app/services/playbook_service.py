from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import Playbook


class PlaybookService:
    def __init__(self, directory: Path | None = None):
        self.directory = directory or Path(__file__).resolve().parent.parent / "playbooks"
        self._playbooks = self._load()

    def match(self, industry: str, facts_text: str = "") -> Playbook:
        haystack = f"{industry} {facts_text}".lower()
        best = self._playbooks.get("general")
        best_score = -1
        for playbook in self._playbooks.values():
            if playbook.name == "general":
                continue
            score = sum(1 for keyword in playbook.match_keywords if keyword.lower() in haystack)
            if score > best_score and score > 0:
                best, best_score = playbook, score
        if best is None:
            raise RuntimeError("缺少 general 行业话术模板")
        return best

    def _load(self) -> dict[str, Playbook]:
        result: dict[str, Playbook] = {}
        for path in self.directory.glob("*.json"):
            playbook = Playbook.model_validate_json(path.read_text(encoding="utf-8"))
            result[playbook.name] = playbook
        return result

