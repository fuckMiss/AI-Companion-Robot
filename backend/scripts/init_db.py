#!/usr/bin/env python
"""
数据库初始化脚本
创建数据库表和初始数据
"""
import asyncio
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 添加项目路径
sys.path.insert(0, '/app')

from app.core.config import settings
from app.core.database import Base
from app.models.models import User, Character, Conversation, Message
from app.core.security import get_password_hash


def init_db():
    """初始化数据库"""
    engine = create_engine(settings.DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    print("✓ 数据库表创建成功")

    # 创建示例角色
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    # 检查是否有示例角色
    existing_char = db.query(Character).filter(Character.name == "智能助手").first()
    if not existing_char:
        sample_character = Character(
            user_id=1,
            name="智能助手",
            description="一个友好且有帮助的 AI 助手",
            personality="友好、耐心、聪明、乐于助人",
            voice="standard",
            system_prompt="你是一个友好、有帮助的 AI 助手。请用中文回答所有问题。",
        )
        db.add(sample_character)
        db.commit()
        print("✓ 示例角色创建成功")

    db.close()


if __name__ == "__main__":
    try:
        init_db()
        print("✓ 数据库初始化完成")
    except Exception as e:
        print(f"✗ 数据库初始化失败: {e}")
        sys.exit(1)
