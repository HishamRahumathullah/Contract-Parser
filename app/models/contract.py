from sqlalchemy import Column, String, Integer, BigInteger, Boolean, Numeric, ForeignKey, JSON, DateTime, func, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base
import uuid

Base = declarative_base()

class Organization(Base):
    __tablename__ = "organizations"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    plan_tier = Column(String, nullable=False, server_default='free')
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    clerk_id = Column(String, unique=True, nullable=False)
    email = Column(String, nullable=False)
    role = Column(String, nullable=False, server_default='viewer')
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class Contract(Base):
    __tablename__ = "contracts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    r2_key = Column(String, nullable=False)
    file_hash_sha256 = Column(String, unique=True, nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False)
    page_count = Column(Integer, nullable=True)
    is_scanned = Column(Boolean, nullable=False, default=False)
    status = Column(String, nullable=False, server_default='uploaded')
    risk_score = Column(Numeric(3, 2), nullable=True)
    parsed_data_r2_key = Column(String, nullable=True)
    parsed_data_version = Column(Integer, default=1)
    ai_model_version = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    __table_args__ = (
        CheckConstraint("status IN ('uploaded','processing','analyzed','failed','deleted')", name="valid_status"),
    )

class Clause(Base):
    __tablename__ = "clauses"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id = Column(UUID(as_uuid=True), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False)
    clause_type = Column(String, nullable=False)
    text_content = Column(String, nullable=False)
    risk_level = Column(String, nullable=False)
    page_number = Column(Integer, nullable=True)
    bounding_box = Column(JSON, nullable=True)
    confidence_score = Column(Numeric(3, 2), nullable=False)
    ai_model_version = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    __table_args__ = (
        CheckConstraint("risk_level IN ('low','medium','high','critical')"),
        CheckConstraint("confidence_score BETWEEN 0 AND 1"),
    )
