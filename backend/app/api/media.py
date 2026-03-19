from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from pathlib import Path
from uuid import uuid4

from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User


router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("/images")
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 目前仅做“图片上传 + 返回 URL”，给后续多模态理解预留
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持图片文件")

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="仅支持 png/jpg/jpeg/webp")

    upload_dir = Path(__file__).resolve().parent.parent / "static" / "uploads" / "images"
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{current_user.id}_{uuid4().hex}{suffix}"
    dest = upload_dir / filename

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="空文件")
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片过大（最大 10MB）")

    dest.write_bytes(contents)

    return {"url": f"/static/uploads/images/{filename}"}

