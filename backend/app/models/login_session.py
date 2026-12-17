from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class LoginSession(Base):
    """One signed-in browser. Deleting the row signs that browser out."""

    __tablename__ = "login_sessions"

    # Random, and only accepted inside a cookie signed by the server.
    id: Mapped[str] = mapped_column(String(32), primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # The cookie can end earlier. This only says when the row can be removed.
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
