"""SQLAlchemy database engine, session management, and persistent alert/prediction models."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


class AlertRecord(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_code = Column(String(64), unique=True, index=True, nullable=False)
    entity_id = Column(String(64), index=True, nullable=False)
    entity_type = Column(String(32), nullable=False)  # machine | production_line | material | workforce
    production_line_id = Column(String(64), nullable=True)
    disruption_type = Column(String(64), nullable=False)
    severity = Column(String(16), index=True, nullable=False)  # LOW | MEDIUM | HIGH | CRITICAL
    status = Column(String(24), index=True, default="ACTIVE")    # ACTIVE | ACKNOWLEDGED | RESOLVED
    ml_probability = Column(Float, nullable=False)
    operational_risk_score = Column(Float, nullable=False)
    business_impact_score = Column(Float, nullable=False)
    estimated_downtime_hours = Column(Float, nullable=False)
    estimated_financial_impact_usd = Column(Float, nullable=False)
    root_cause_summary = Column(Text, nullable=False)
    contributing_factors_json = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    responsible_team = Column(String(128), nullable=False)
    is_synthetic = Column(Boolean, default=False)
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class PredictionLog(Base):
    __tablename__ = "prediction_logs"

    id = Column(Integer, primary_key=True, index=True)
    entity_id = Column(String(64), index=True, nullable=False)
    prediction_type = Column(String(48), nullable=False)
    ml_probability = Column(Float, nullable=False)
    operational_risk_score = Column(Float, nullable=False)
    business_impact_score = Column(Float, nullable=False)
    risk_level = Column(String(16), nullable=False)
    payload_json = Column(Text, nullable=False)
    result_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RecommendationStatusRecord(Base):
    __tablename__ = "recommendation_statuses"

    id = Column(Integer, primary_key=True, index=True)
    action_id = Column(String(64), unique=True, index=True, nullable=False)
    status = Column(String(24), default="Pending", nullable=False)  # Pending | In Progress | Completed
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
