"""Akses API dengan kunci per peran. Ganti dengan SSO perusahaan saat produksi, lihat docs/OPERASI.md."""

import hmac
import os
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

ROLES = {"mekanik", "foreman", "planner", "spv", "qhse", "sistem", "admin"}


@dataclass(frozen=True)
class User:
    name: str
    role: str


def _keys() -> list[tuple[str, User]]:
    out = []
    for item in filter(None, (x.strip() for x in os.getenv("PBMM_API_KEYS", "").split(","))):
        try:
            name, role, key = item.split(":", 2)
        except ValueError:
            raise RuntimeError("PBMM_API_KEYS harus berformat nama:peran:kunci") from None
        if role not in ROLES or len(key) < 24:
            raise RuntimeError(f"PBMM_API_KEYS untuk '{name}': peran tidak dikenal atau kunci kurang dari 24 karakter")
        out.append((key, User(name, role)))
    return out


def current_user(x_api_key: str = Header(default="")) -> User:
    keys = _keys()
    if not keys and os.getenv("PBMM_DEV") == "1":
        return User("developer", "admin")
    found = None
    for key, user in keys:
        if hmac.compare_digest(key.encode(), x_api_key.encode()):
            found = user
    if found is None:
        raise HTTPException(401, "Kunci API salah atau belum diisi")
    return found


def need(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role != "admin" and user.role not in roles:
            raise HTTPException(403, f"Hanya untuk peran: {', '.join(roles)}")
        return user

    return check
