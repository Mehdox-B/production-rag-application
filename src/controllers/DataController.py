from controllers.BaseController import BaseController
from helpers.config import Settings, get_settings
from fastapi import UploadFile
from models import ResponseSignal
from .ProjectController import ProjectController
import re
import os

class DataController(BaseController):

    def __init__(self, settings:Settings = get_settings()):
        super().__init__(settings)
        self.file_size_scale = 1024 * 1024  # 1 MB in bytes

    async def validate_file(self, file: UploadFile)-> dict:
        if file.content_type not in self.settings.FILE_ALLOWED_EXTENSIONS_TYPES:
            return {
                "error": f"{ResponseSignal.FILE_TYPE_NOT_ALLOWED.value}. Allowed types: {self.settings.FILE_ALLOWED_EXTENSIONS_TYPES}"
                }
        
        if file.size > self.settings.FILE_MAX_SIZE_MB * self.file_size_scale:
            return {
                "error": f"{ResponseSignal.FILE_SIZE_EXCEEDED.value} of {self.settings.FILE_MAX_SIZE_MB} MB."
                }
        
        return {
                "file_validation_status": ResponseSignal.FILE_VALIDATED.value,
                "file_upload_status": ResponseSignal.FILE_UPLOAD_SUCCESS.value
                }
    async def generate_unique_filepath(self,filename:str,project_id:str)->str:
        random_key = self.generate_random_string()
        project_path = ProjectController().get_project_path(project_id=project_id)

        cleaned_filename = await self.get_clean_filename(origin_filename=filename)

        new_filepath = os.path.join(project_path , random_key + "_" + cleaned_filename)

        while os.path.exists(new_filepath):
            random_key = self.generate_random_string()
            new_filepath = os.path.join(project_path 
                                        , random_key + "_" 
                                        + cleaned_filename)
        
        return new_filepath , random_key +"_"+ cleaned_filename
    
    async def get_clean_filename(self,origin_filename:str)->str:
        # remove any special characters (@,#,*, etc ...) , execpt underscore and .
        cleaned_filename = re.sub(r'[^\w.]',"",origin_filename.strip())

        # replace spaces with underscores
        cleaned_filename = cleaned_filename.replace(" ","_")

        return cleaned_filename




        