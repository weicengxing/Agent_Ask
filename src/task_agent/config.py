from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field


class Settings(BaseModel):
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    database_path: Path | None = None
    runbook_dir: Path | None = None

    @property
    def resolved_database_path(self) -> Path:
        return self.database_path or self.project_root / "task_agent.db"

    @property
    def resolved_runbook_dir(self) -> Path:
        return self.runbook_dir or self.project_root / "data" / "runbooks"


@lru_cache
def get_settings() -> Settings:
    return Settings()

