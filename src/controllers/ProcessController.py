from .BaseController import BaseController
from .ProjectController import ProjectController
import os
from langchain_community.document_loaders import TextLoader
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from models import ProcessEnums
from typing import List 

class ProcessController(BaseController):
    def __init__(self,project_id:str):
        super().__init__()
        self.project_id = project_id
        self.project_path = ProjectController().get_project_path(project_id=project_id)

    async def get_file_extension(self,file_id:str)->str:
        return os.path.splitext(file_id)[-1]

    
    async def get_file_loader(self,file_id:str):
        
        file_extension = await self.get_file_extension(file_id=file_id)
        file_path = os.path.join(self.project_path,file_id)

        if file_extension == ProcessEnums.TEXT.value:
            return TextLoader(file_path=file_path, 
                              encoding="utf-8",
                              autodetect_encoding=True )
        
        if file_extension == ProcessEnums.PDF.value:
            return PyMuPDFLoader(file_path=file_path)

        return None
    
    async def get_file_content(self,file_id:str)->List[Document]:
        loader = await self.get_file_loader(file_id=file_id)
        return loader.load()

    async def process_file_content(self,file_content:List[Document],
                                   file_id:str,
                                   chunk_size: int=100,
                                   overlap_size: int=20)->List[Document]:
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=overlap_size,
            length_function=len
        )

        file_content_texts = [
            rec.page_content for rec in file_content
        ]
        file_content_metadata = [
            rec.metadata for rec in file_content
        ]

        chunks = text_splitter.create_documents(
            texts=file_content_texts,
            metadatas=file_content_metadata
        )

        return chunks