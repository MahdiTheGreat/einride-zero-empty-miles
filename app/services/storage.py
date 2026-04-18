"""In-memory storage for saved companies and recent searches.

Replace with a database or Redis in production.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.schemas import (
    Candidate,
    OutreachResponse,
    RecentSearch,
    SavedItem,
)


class Storage:
    def __init__(self) -> None:
        self._saved: dict[str, SavedItem] = {}
        self._recent_searches: list[RecentSearch] = []

    # --- saved companies ---

    def list_saved(self) -> list[SavedItem]:
        return list(self._saved.values())

    def save_company(
        self,
        company: Candidate,
        draft: Optional[OutreachResponse] = None,
    ) -> None:
        self._saved[company.id] = SavedItem(
            company=company,
            saved_at=datetime.now(timezone.utc),
            draft=draft,
        )

    def remove_saved(self, company_id: str) -> bool:
        return self._saved.pop(company_id, None) is not None

    def get_saved(self, company_id: str) -> Optional[SavedItem]:
        return self._saved.get(company_id)

    # --- recent searches ---

    def list_recent_searches(self) -> list[RecentSearch]:
        return list(reversed(self._recent_searches[-50:]))

    def add_recent_search(self, search: RecentSearch) -> None:
        search.ts = datetime.now(timezone.utc)
        self._recent_searches.append(search)


storage = Storage()
