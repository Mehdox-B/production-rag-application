from enum import Enum

class ResponseSignal(Enum):
    
    FILE_VALIDATED = "File validated successfully."
    FILE_TYPE_NOT_ALLOWED = "File type is not allowed."
    FILE_SIZE_EXCEEDED = "File size exceeds the maximum allowed size."
    FILE_UPLOAD_SUCCESS = "File uploaded successfully."
    FILE_UPLOAD_FAILED = "File upload failed."
    PROCESSING_FAILED = "File processing failed"
    PROCESSING_SUCCESS = "File processed successfully"