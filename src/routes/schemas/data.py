from pydantic import BaseModel
from typing import Optional

class ProcessRequest(BaseModel):
    file_id : str
    chunck_size : Optional[int] = 100
    overlap_size : Optional[int] = 20
    # Using 'Do' to mention that the user who control this parameter  
    do_reset : Optional[int] = 0
