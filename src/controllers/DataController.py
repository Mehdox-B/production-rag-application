from controllers.BaseController import BaseController
from helpers.config import Settings, get_settings
from fastapi import UploadFile
from models import ResponseSignal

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

        