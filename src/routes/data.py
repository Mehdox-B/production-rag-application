from fastapi import FastAPI,APIRouter,Depends,UploadFile
from helpers.config import get_settings,Settings
from controllers import DataController

data_router = APIRouter(
    prefix="/api/v1/data",
    tags=["api","v1","data"]
)

@data_router.post("/upload/{project_id}")
async def file_upload(project_id:int,file:UploadFile,settings:Settings = Depends(get_settings))->dict:

    uploaded_file_status = await DataController(settings=settings).validate_file(file=file)

    if "error" in uploaded_file_status:
        return {
            "error": uploaded_file_status["error"]
        }    
    return {
        "project_id": project_id,
        "file_name": file.filename,
        "file_content_type": file.content_type,
        "file_size": file.size,
        "uploaded_file_status": uploaded_file_status
    }
