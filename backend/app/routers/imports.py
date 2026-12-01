from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.services.import_workbook import import_workbook

router = APIRouter(prefix="/import", tags=["import"])

MAX_BYTES = 10 * 1024 * 1024


@router.post("/excel", status_code=201)
def import_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    content = file.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="El archivo es demasiado grande")
    return import_workbook(db, user_id, content)