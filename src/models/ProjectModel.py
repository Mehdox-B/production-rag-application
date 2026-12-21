from models.BaseDataModel import BaseDataModel
from .enums.DatabaseEnums import DatabaseEnums
from .db_schemes import Project

class ProjectModel(BaseDataModel):
    def __init__(self, db_client):
        super().__init__(db_client=db_client)
        self.collection = self.db_client[DatabaseEnums.COLLECTION_PROJECT_NAME.value]

    async def create_project(self, project: Project) -> Project:
        # Omit an unset _id so the MongoDB driver generates it.
        document = project.model_dump(by_alias=True , exclude_unset=True)
        result = await self.collection.insert_one(document)
        project.id = result.inserted_id
        return project

    async def get_project_or_create_one(self, project_id: str) -> Project:
        record = await self.collection.find_one({"project_id": project_id})
        if record is None:
            return await self.create_project(Project(project_id=project_id))

        # ** is for transorming a json response to Project Structure
        return Project(**record)
    
    async def get_all_projects(self , page:int=1 , page_size:int=10):

        # Count the total number of documents in the database
        total_documents = await self.collection.count_documents({})

        # Count the total number of pages in the collection
        total_pages = total_documents // page_size
        if total_documents % page_size > 0:
            total_pages += 1

        cursor = self.collection.find().skip((page-1) * page_size).limit(page_size)
        project = []

        async for documents in cursor:
            project.append(
                Project(**documents)
            )

        return project , total_pages
