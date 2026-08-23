from fastapi import APIRouter

from backend.app.api.dependencies import DBSession
from backend.app.models import AppSetting
from backend.app.schemas import SettingsRead, SettingsUpdate
from backend.app.settings import get_settings

router = APIRouter(prefix="/settings", tags=["settings"])


def current_settings(db: DBSession) -> SettingsRead:
    row = db.get(AppSetting, "study")
    values = row.value if row else {}
    return SettingsRead(
        desired_retention=float(
            values.get("desired_retention", get_settings().desired_retention)
        ),
        ignore_accents=bool(values.get("ignore_accents", True)),
        ollama_chat_model=(
            str(values["ollama_chat_model"])
            if values.get("ollama_chat_model")
            else None
        ),
        ollama_embedding_model=(
            str(values["ollama_embedding_model"])
            if values.get("ollama_embedding_model")
            else None
        ),
        volatile_max_age_days=int(values.get("volatile_max_age_days", 90)),
    )


@router.get("", response_model=SettingsRead)
def read_settings(db: DBSession) -> SettingsRead:
    return current_settings(db)


@router.patch("", response_model=SettingsRead)
def patch_settings(data: SettingsUpdate, db: DBSession) -> SettingsRead:
    row = db.get(AppSetting, "study")
    if not row:
        row = AppSetting(key="study", value={})
        db.add(row)
    values = dict(row.value)
    values.update(data.model_dump(exclude_none=True))
    row.value = values
    db.commit()
    return current_settings(db)
