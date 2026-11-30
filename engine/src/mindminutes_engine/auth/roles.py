"""Peran aplikasi (D-010). admin = kelola sistem; dpo = awasi (DSR & audit). Ditegakkan di engine, menu UI hanya cermin."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PersonRole

ROLES = ("admin", "dpo")


def roles_of(s: Session, person_id: str) -> list[str]:
    return sorted(r.role for r in s.scalars(select(PersonRole).where(PersonRole.person_id == person_id)))


def set_roles(s: Session, person_id: str, roles: list[str], by: str) -> tuple[list[str], list[str]]:
    """(ditambah, dicabut)."""
    want = {r for r in roles if r in ROLES}
    have = {r.role: r for r in s.scalars(select(PersonRole).where(PersonRole.person_id == person_id))}
    added = sorted(want - set(have))
    removed = sorted(set(have) - want)
    for r in added:
        s.add(PersonRole(person_id=person_id, role=r, granted_by=by))
    for r in removed:
        s.delete(have[r])
    s.flush()
    return added, removed


def count_with_role(s: Session, role: str) -> int:
    return len(list(s.scalars(select(PersonRole.person_id).where(PersonRole.role == role))))
