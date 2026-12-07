"""Bounded read-only examples, exclusively from the designated non-login account."""

from uuid import UUID

import sqlalchemy as sa
from pydantic import BaseModel
from sqlalchemy.engine import Engine

from experimentlab_api.db import schema as s
from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.models import RunView
from experimentlab_api.runs.service import RunService

from .identity import CURATED_EMAIL, CURATED_OWNER_ID, CURATED_PASSWORD_DISABLED


class DemoDataset(BaseModel):
    id: UUID
    name: str
    classification: str
    license: str | None


class DemoExample(BaseModel):
    name: str
    run: RunView


class DemoWorkspace(BaseModel):
    mode: str = "demo"
    read_only: bool = True
    datasets: list[DemoDataset]
    examples: list[DemoExample]


def examples(engine: Engine, owner_id: UUID | None, *, environment: str) -> list[DemoExample]:
    if environment != "demo" or owner_id != CURATED_OWNER_ID:
        return []
    actor = Actor(CURATED_OWNER_ID, read_only=True)
    with engine.connect() as db:
        dedicated = db.execute(
            sa.select(s.users.c.id).where(
                s.users.c.id == CURATED_OWNER_ID,
                s.users.c.email == CURATED_EMAIL,
                s.users.c.password_hash == CURATED_PASSWORD_DISABLED,
                s.users.c.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if dedicated is None:
            return []
        repositories = Repositories(db, actor=actor)
        rows = repositories.runs.history(
            experiment_id=None, status="succeeded", run_type=None, limit=3, offset=0
        )
        names = {
            row["id"]: repositories.experiments.get(row["experiment_id"])["name"] for row in rows
        }
    return [
        DemoExample(name=names[row["id"]], run=RunService(engine, None).get(actor, row["id"]))
        for row in rows
    ]
