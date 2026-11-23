from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_student
from backend.app.database import get_db
from backend.app.models import Resource, Student, Topic
from backend.app.schemas.learning_resource import LearningResourceRead

router = APIRouter(prefix='/topics', tags=['topic learning resources'])


@router.get('/{topic_id}/resources', response_model=list[LearningResourceRead])
def topic_resources(topic_id: int, db: Annotated[Session, Depends(get_db)],
                    student: Annotated[Student, Depends(get_current_student)]):
    topic = db.get(Topic, topic_id)
    if topic is None:
        raise HTTPException(404, 'Topic not found')
    result = []
    for resource in db.scalars(select(Resource).where(
            Resource.topic_id == topic_id, Resource.resource_type == 'learning_link'
    ).order_by(Resource.id)):
        try:
            result.append(LearningResourceRead(
                id=resource.id, subject_id=topic.subject_id, subject_name=topic.subject.name,
                topic_id=topic.id, topic_name=topic.name, title=resource.title,
                provider=resource.provider, url=resource.url, description=resource.description,
                verified_on=resource.verified_on,
            ))
        except (ValidationError, ValueError):
            raise HTTPException(409, 'Curated resource metadata is invalid; contact the administrator') from None
    return result
