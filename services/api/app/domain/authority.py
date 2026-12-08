from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ChairpersonAuthority, User
from app.routes.auth import get_current_user


def require_chairperson(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    authority = db.get(ChairpersonAuthority, 1)
    if authority is None or authority.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chairperson authority is required for this action.",
        )
    return user
