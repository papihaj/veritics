
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.schema import Comment


def create_comment(
    db: Session,
    project_id: int,
    user_id: str,
    user_email: str,
    content: str,
    category: str,
    file_id: int | None = None,
    parent_id: int | None = None,
) -> dict:
    comment = Comment(
        project_id=project_id,
        category=category,
        file_id=file_id,
        parent_id=parent_id,
        user_id=user_id,
        user_email=user_email,
        content=content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return _comment_to_dict(comment)


def get_comments(
    db: Session,
    project_id: int,
    category: str | None = None,
    file_id: int | None = None,
) -> list[dict]:
    query = db.query(Comment).filter(
        Comment.project_id == project_id,
        Comment.parent_id.is_(None),
    )
    if category:
        query = query.filter(Comment.category == category)
    if file_id is not None:
        query = query.filter(Comment.file_id == file_id)

    comments = query.order_by(Comment.created_at.desc()).all()
    return [_comment_to_dict(c, include_replies=True) for c in comments]


def delete_comment(db: Session, comment_id: int, user_id: str) -> bool:
    comment = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.user_id == user_id,
    ).first()
    if not comment:
        return False
    db.delete(comment)
    db.commit()
    return True


def get_comment_counts(db: Session, project_id: int) -> dict[str, int]:
    rows = (
        db.query(Comment.category, func.count(Comment.id))
        .filter(Comment.project_id == project_id)
        .group_by(Comment.category)
        .all()
    )
    return dict(rows)


def _comment_to_dict(comment: Comment, include_replies: bool = False) -> dict:
    d = {
        "id": comment.id,
        "project_id": comment.project_id,
        "category": comment.category,
        "file_id": comment.file_id,
        "parent_id": comment.parent_id,
        "user_id": comment.user_id,
        "user_email": comment.user_email,
        "content": comment.content,
        "created_at": comment.created_at.isoformat() if comment.created_at else None,
        "updated_at": comment.updated_at.isoformat() if comment.updated_at else None,
        "replies": [],
    }
    if include_replies and comment.replies:
        d["replies"] = [
            _comment_to_dict(r, include_replies=False)
            for r in sorted(comment.replies, key=lambda x: x.created_at)
        ]
    return d
