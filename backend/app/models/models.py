from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Float, ForeignKey
from sqlalchemy.sql import func
from .database import Base

class Scene(Base):
    __tablename__ = "scenes"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    preset_config = Column(JSON)
    is_preset = Column(Integer, default=0)
    create_time = Column(DateTime, default=func.now())
    update_time = Column(DateTime, default=func.now(), onupdate=func.now())

class Material(Base):
    __tablename__ = "materials"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_path = Column(String(500), nullable=False)
    vector_index_path = Column(String(500))
    scene_id = Column(Integer, index=True)
    create_time = Column(DateTime, default=func.now())

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    scene_id = Column(Integer, nullable=False, index=True)
    material_ids = Column(JSON)
    config = Column(JSON)
    status = Column(Integer, default=0)
    audio_path = Column(String(500))
    create_time = Column(DateTime, default=func.now())
    end_time = Column(DateTime)

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, nullable=False, index=True)
    speaker = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    ai_suggestions = Column(JSON)
    timestamp = Column(DateTime, default=func.now())

class EvaluationReport(Base):
    __tablename__ = "evaluation_reports"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, nullable=False, unique=True, index=True)
    total_score = Column(Float, nullable=False)
    dimension_scores = Column(JSON)
    advantages = Column(Text)
    risks = Column(Text)
    follow_up = Column(Text)
    create_time = Column(DateTime, default=func.now())

class SystemConfig(Base):
    __tablename__ = "system_configs"
    id = Column(Integer, primary_key=True, index=True)
    config_key = Column(String(100), nullable=False, unique=True)
    config_value = Column(Text)
    description = Column(String(255))
    update_time = Column(DateTime, default=func.now(), onupdate=func.now())
