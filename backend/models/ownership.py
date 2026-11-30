"""Ownership shared by all financial records."""
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column


class OwnedRecord:
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
