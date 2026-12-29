"""Pengaturan dari environment dan file YAML di folder configs."""

import os
from functools import lru_cache
from pathlib import Path

import yaml


def storage_dir() -> Path:
    path = Path(os.getenv("PBMM_STORAGE", "storage"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_url() -> str:
    return os.getenv("DATABASE_URL") or f"sqlite:///{storage_dir() / 'pbmm.db'}"


@lru_cache
def load(name: str) -> dict:
    folder = Path(os.getenv("PBMM_CONFIGS", "configs"))
    with open(folder / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
