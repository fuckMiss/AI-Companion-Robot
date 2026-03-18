from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.models.models import Character, User
from app.schemas.schemas import (
    Character as CharacterSchema,
    CharacterCreate,
    CharacterUpdate,
)
from app.api.auth import get_current_user

router = APIRouter(prefix="/api/characters", tags=["characters"])


@router.post("/", response_model=CharacterSchema)
async def create_character(
    character: CharacterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    创建新的 AI 角色
    """
    db_character = Character(
        user_id=current_user.id,
        name=character.name,
        description=character.description,
        personality=character.personality,
        voice=character.voice,
        avatar=character.avatar,
        system_prompt=character.system_prompt,
    )
    db.add(db_character)
    db.commit()
    db.refresh(db_character)

    return db_character


@router.get("/", response_model=List[CharacterSchema])
async def list_characters(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    获取当前用户的所有角色
    """
    characters = db.query(Character).filter(
        Character.user_id == current_user.id
    ).all()

    return characters


@router.get("/{character_id}", response_model=CharacterSchema)
async def get_character(
    character_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    获取特定角色
    """
    character = db.query(Character).filter(
        Character.id == character_id,
        Character.user_id == current_user.id,
    ).first()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在",
        )

    return character


@router.put("/{character_id}", response_model=CharacterSchema)
async def update_character(
    character_id: int,
    character_update: CharacterUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    更新角色信息
    """
    character = db.query(Character).filter(
        Character.id == character_id,
        Character.user_id == current_user.id,
    ).first()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在",
        )

    # 更新字段
    for field, value in character_update.dict(exclude_unset=True).items():
        setattr(character, field, value)

    db.commit()
    db.refresh(character)

    return character


@router.delete("/{character_id}")
async def delete_character(
    character_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    删除角色
    """
    character = db.query(Character).filter(
        Character.id == character_id,
        Character.user_id == current_user.id,
    ).first()

    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在",
        )

    db.delete(character)
    db.commit()

    return {"message": "角色已删除"}
