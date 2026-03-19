#!/usr/bin/env python
"""
数据库初始化脚本
创建数据库表、默认用户和默认角色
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

    # 创建默认用户和角色
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    try:
        # 1. 创建或获取默认用户
        default_user = db.query(User).filter(User.username == "admin").first()
        if not default_user:
            print("创建默认用户: admin/admin123")
            hashed_password = get_password_hash("admin123")
            default_user = User(
                username="admin",
                email="admin@ai-companion.local",
                password_hash=hashed_password
            )
            db.add(default_user)
            db.commit()
            db.refresh(default_user)
            print(f"✓ 默认用户创建成功 (ID: {default_user.id})")
        else:
            print(f"✓ 默认用户已存在 (ID: {default_user.id})")

        # 2. 创建默认角色
        sample_character = db.query(Character).filter(
            Character.user_id == default_user.id,
            Character.name == "智能助手"
        ).first()
        
        if not sample_character:
            print(f"为用户 {default_user.username} 创建默认角色")
            sample_character = Character(
                user_id=default_user.id,
                name="智能助手",
                description="一个友好且有帮助的 AI 助手",
                personality="友好、耐心、聪明、乐于助人",
                voice="standard",
                avatar="https://api.dicebear.com/7.x/avataaars/svg?seed=assistant",
                system_prompt="你是一个友好、有帮助的 AI 助手。请用中文回答所有问题。",
                is_active=True
            )
            db.add(sample_character)
            db.commit()
            db.refresh(sample_character)
            print(f"✓ 默认角色创建成功 (ID: {sample_character.id})")
        else:
            print(f"✓ 默认角色已存在 (ID: {sample_character.id})")

        # 3. 验证外键关系
        print("\n数据库初始化验证:")
        user_count = db.query(User).count()
        character_count = db.query(Character).count()
        print(f"  - 用户总数: {user_count}")
        print(f"  - 角色总数: {character_count}")

    except Exception as e:
        print(f"✗ 初始化过程中出错: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    try:
        init_db()
        print("\n✓ 数据库初始化完成")
        print("\n快速开始:")
        print("  1. 使用默认用户登录: admin / admin123")
        print("  2. API 文档: http://localhost:8000/docs")
        print("  3. 创建新角色或开始聊天")
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        sys.exit(1)

