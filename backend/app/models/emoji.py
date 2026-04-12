from datetime import date, datetime

from sqlalchemy import Integer, SmallInteger, Float, Date, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EmojiRecord(Base):
    __tablename__ = "emoji_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    epoch_number: Mapped[int] = mapped_column(Integer, nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class EpochStatistics(Base):
    __tablename__ = "epoch_statistics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id"), nullable=False
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    epoch_number: Mapped[int] = mapped_column(Integer, nullable=False)
    participant_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    variance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    score_1_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_2_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_3_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_4_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_5_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_6_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    understand_gain: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    understand_loss: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
