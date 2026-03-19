from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True)
    email = Column(String(100), unique=True, index=True)
    password_hash = Column(String(255))
    avatar_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    characters = relationship("Character", back_populates="owner")
    conversations = relationship("Conversation", back_populates="user")
    messages = relationship("Message", back_populates="user")


class Character(Base):
    __tablename__ = "characters"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    name = Column(String(100))
    description = Column(Text)
    personality = Column(Text)
    voice = Column(String(50))
    avatar = Column(String(255))
    is_active = Column(Boolean, default=True)
    system_prompt = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    owner = relationship("User", back_populates="characters")
    conversations = relationship("Conversation", back_populates="character")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    character_id = Column(Integer, ForeignKey("characters.id"), index=True)
    title = Column(String(200))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="conversations")
    character = relationship("Character", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    role = Column(String(10))  # "user" 或 "assistant"
    content = Column(Text)
    # metadata = Column(JSON, nullable=True)
    meta_data = Column(JSON, nullable=True, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    # 关系
    conversation = relationship("Conversation", back_populates="messages")
    user = relationship("User", back_populates="messages")


class MemorySummary(Base):
    """
    长期记忆摘要表
    存储对话历史的定期摘要，用于减少 token 消耗
    """
    __tablename__ = "memory_summaries"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), index=True)
    
    # 记录范围
    start_message_id = Column(Integer, nullable=True)
    end_message_id = Column(Integer, nullable=True)
    message_count = Column(Integer, default=0)
    
    # 摘要内容
    summary = Column(Text)  # 对话摘要
    key_points = Column(JSON, nullable=True)  # 关键点列表
    topics = Column(JSON, nullable=True)  # 主题标签
    
    # 元数据
    tokens_used = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    conversation = relationship("Conversation")


class MemoryConfig(Base):
    """
    每个对话的内存配置
    """
    __tablename__ = "memory_configs"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), unique=True, index=True)
    
    # 短期记忆配置
    short_term_size = Column(Integer, default=10)  # 保留最近 N 条消息
    
    # 长期记忆配置
    summarize_interval = Column(Integer, default=20)  # 每 N 条消息进行一次摘要
    max_summary_age_days = Column(Integer, default=30)  # 摘要保留时间
    
    # Token 控制
    max_context_tokens = Column(Integer, default=2000)  # 最大上下文 token
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    conversation = relationship("Conversation")
