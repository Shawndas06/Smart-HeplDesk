from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Response
from typing import List, Optional
from .models import FileUpload, FileOut, FileAccess, FileDownload
from .crud import file_crud
from .dependencies import verify_internal_token
import mimetypes

router = APIRouter()

@router.post("/upload", response_model=FileOut)
async def upload_file(
    file: UploadFile = File(...),
    task_id: Optional[str] = Query(None),
    access: FileAccess = Query(FileAccess.PRIVATE),
    current_user: dict = Depends(verify_internal_token)
):
    file_data = await file.read()
    
    content_type = file.content_type or mimetypes.guess_type(file.filename)[0] or "application/octet-stream"
    file_type = file_crud._determine_file_type(content_type)
    
    file_upload = FileUpload(
        filename=file.filename,
        content_type=content_type,
        size=len(file_data),
        file_type=file_type,
        access=access,
        task_id=task_id
    )
    
    user_id = current_user.get("sub")
    return await file_crud.upload_file(file_data, file.filename, content_type, user_id, file_upload)

@router.get("/{file_id}", response_model=FileOut)
async def get_file(file_id: str, current_user: dict = Depends(verify_internal_token)):
    file = await file_crud.get_file_by_id(file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    return file

@router.get("/{file_id}/download")
async def download_file(file_id: str, current_user: dict = Depends(verify_internal_token)):
    file_data = await file_crud.download_file(file_id)
    if not file_data:
        raise HTTPException(status_code=404, detail="File not found")
    
    file_info = await file_crud.get_file_by_id(file_id)
    return Response(
        content=file_data,
        media_type=file_info.content_type,
        headers={"Content-Disposition": f"attachment; filename={file_info.filename}"}
    )

@router.get("/{file_id}/url", response_model=FileDownload)
async def get_download_url(
    file_id: str, 
    expires_in: int = Query(3600, ge=60, le=86400),
    current_user: dict = Depends(verify_internal_token)
):
    file = await file_crud.get_file_by_id(file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    
    download_url = await file_crud.get_download_url(file_id, expires_in)
    if not download_url:
        raise HTTPException(status_code=500, detail="Failed to generate download URL")
    
    return FileDownload(download_url=download_url, expires_in=expires_in)

@router.get("/task/{task_id}", response_model=List[FileOut])
async def get_task_files(task_id: str, current_user: dict = Depends(verify_internal_token)):
    return await file_crud.get_files_by_task(task_id)

@router.get("/user/{user_id}", response_model=List[FileOut])
async def get_user_files(
    user_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    current_user: dict = Depends(verify_internal_token)
):
    return await file_crud.get_files_by_user(user_id, skip, limit)

@router.delete("/{file_id}")
async def delete_file(file_id: str, current_user: dict = Depends(verify_internal_token)):
    success = await file_crud.delete_file(file_id)
    if not success:
        raise HTTPException(status_code=404, detail="File not found")
    return {"message": "File deleted successfully"}

@router.post("/cleanup")
async def cleanup_old_files(
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(verify_internal_token)
):
    deleted_count = await file_crud.cleanup_old_files(days)
    return {"message": f"Cleaned up {deleted_count} old files"}
