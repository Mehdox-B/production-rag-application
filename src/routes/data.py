from fastapi import FastAPI,APIRouter,Depends,UploadFile , Request
from helpers.config import get_settings,Settings
from controllers import DataController
from fastapi import status
from fastapi.responses import JSONResponse
from controllers import ProjectController
from controllers import ProcessController
import os
import aiofiles
from models import ResponseSignal
import logging
from .schemas.data import ProcessRequest
from models.ProjectModel import ProjectModel
from models.ChunkModel import ChunkModel
from models.db_schemes import DataChunk


logger = logging.getLogger(name='uvicorn.error')

data_router = APIRouter(
    prefix="/api/v1/data",
    tags=["api","v1","data"]
)

@data_router.post("/upload/{project_id}")
async def file_upload(request: Request , project_id:str,file:UploadFile,settings:Settings = Depends(get_settings))->dict:

    # Instanciate ProjectModel Class
    project_model = ProjectModel(
          db_client=request.app.db_client
     )


    project = await project_model.get_project_or_create_one(project_id=project_id)

    data_controller = DataController(settings=settings)
    uploaded_file_status = await data_controller.validate_file(file=file)

    # Valide the file and return an error response if the file is not valid
    if "error" in uploaded_file_status:
        return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "project_id": project_id,
                "file_name": file.filename,
                "file_content_type": file.content_type,
                "signal": uploaded_file_status["error"]
            }
        )
    # Set the project and file storage path using the ProjectController
    # project_storage_path = ProjectController().get_project_path(project_id=project_id)
    # file_storage_path = os.path.join(project_storage_path,file.filename)
    file_storage_path , file_id = await data_controller.generate_unique_filepath(
        filename=file.filename,
        project_id=project_id)

    try:
        async with aiofiles.open(file_storage_path, "wb") as buffer:    
            while chunk := await file.read(settings.FILE_DEFAULT_CHUNK_SIZE):
                await buffer.write(chunk)
    
    except Exception as e:

            logger.error(f"Error while uploading file : {e}")
            
            return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "project_id": project_id,
                "file_name": file.filename,
                "file_content_type": file.content_type,
                "signal": uploaded_file_status["error"]
            }
        )

    # Return file upload status , file storage status and their database docs's id
    return JSONResponse(
        content={
            "file_id": file_id,
            "db_project_id": str(project.id),
            "docs_project_id":project_id,
            "signal" : ResponseSignal.FILE_UPLOAD_SUCCESS.value
        }
    )

@data_router.post("/process/{project_id}")
async def file_process_endpoint(request:Request , project_id:str , process_request:ProcessRequest)->JSONResponse:
     
     file_id = process_request.file_id
     chunck_size = process_request.chunck_size
     overlap_size = process_request.overlap_size
     do_reset = process_request.do_reset

     project_model = ProjectModel(

          db_client= request.app.db_client
     ) 
     
     project = await project_model.get_project_or_create_one(project_id=project_id)

     process_controller = ProcessController(project_id=project_id)
     
     file_content = await process_controller.get_file_content(file_id=file_id)

     file_chunks = await process_controller.process_file_content(file_id=file_id,
                                                                file_content=file_content,
                                                                chunk_size=chunck_size,
                                                                overlap_size=overlap_size)
     if file_chunks is None or len(file_chunks) == 0:
          return JSONResponse(
               status_code= status.HTTP_400_BAD_REQUEST,
               content={
                    "file_id" : file_id,
                    "signal" : ResponseSignal.PROCESSING_FAILED
               }
          )

     file_chunks_records = [

         DataChunk(
              chunk_text=chunks.page_content,
              chunk_metadata=chunks.metadata,
              chunk_order=i+1,
              chunk_project_id= project.id
         )
        for i , chunks in enumerate(file_chunks)
    ]

    # Instanciate Chunk tModel Class
     chunk_model = ChunkModel(
          db_client=request.app.db_client
     )

     if do_reset == 1:
          await chunk_model.delete_chunks_by_project_id(project_id=project_id)

     
     inserted_records = await chunk_model.insert_many_chunks(chunks=file_chunks_records)

     
     return JSONResponse(
          content={
               "signal": ResponseSignal.PROCESSING_SUCCESS.value,
               "nm_inserted_chunks" : inserted_records
          }
     )
          
    
