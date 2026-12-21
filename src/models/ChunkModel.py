from .BaseDataModel import BaseDataModel
from .db_schemes.data_chunks import DataChunk
from .enums.DatabaseEnums import DatabaseEnums
from bson import ObjectId
from pymongo import InsertOne


class ChunkModel(BaseDataModel):
    def __init__(self, db_client):
        super().__init__(db_client)
        self.collection = self.db_client[DatabaseEnums.COLLECTION_CHUNK_NAME.value]

    # Function to insert a chunk documents in the database
    async def create_chunk(self, chunk:DataChunk):
        
        result =  await self.collection.insert_one(chunk.model_dump(by_alias=True , exclude_unset=True))
        chunk.id = result.inserted_id
        return chunk

    # Function to get a chunk documents from database
    async def get_chunk(self , chunk_id:str):
        result = await self.collection.find_one({
            "_id":ObjectId(str)
        })

        if result is None:
            return None

        return DataChunk(**result)

    # Function to insert many Chunks in the database
    async def insert_many_chunks(self , chunks:list , batch_size:int=100):
        for item in range(0 , len(chunks) , batch_size):
            
            current_batch = chunks[item:item+batch_size]
            
            operations = [
                InsertOne(chunk.model_dump(by_alias=True , exclude_unset=True))
                for chunk in current_batch
            ]

            await self.collection.bulk_write(operations)

        return len(chunks)

    async def delete_chunks_by_project_id(self , project_id:ObjectId):
        result = await self.collection.delete_many({
            "chunk_project_id":project_id
        })

        return result.deleted_count
