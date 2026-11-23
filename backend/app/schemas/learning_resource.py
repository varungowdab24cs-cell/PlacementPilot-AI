from typing import Literal
from datetime import date

from pydantic import BaseModel, HttpUrl, field_validator


class LearningResourceRead(BaseModel):
    id: int
    subject_id: int
    subject_name: str
    topic_id: int
    topic_name: str
    title: str
    provider: str
    url: HttpUrl
    resource_type: Literal['learning_link'] = 'learning_link'
    description: str
    verified_on: date | None = None

    @field_validator('url', mode='before')
    @classmethod
    def safe_destination(cls, value):
        from urllib.parse import urlsplit

        raw = str(value)
        parsed = urlsplit(raw)
        if (parsed.scheme not in ('http', 'https') or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or any(c.isspace() or ord(c) < 32 for c in raw) or '\\' in raw):
            raise ValueError('Invalid public learning destination')
        return raw
