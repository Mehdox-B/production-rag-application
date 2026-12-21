from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from pymongo.results import InsertOneResult

from models.ProjectModel import ProjectModel
from models.db_schemes import Project


class ProjectModelTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.collection = AsyncMock()
        with patch("models.BaseDataModel.get_settings"):
            self.model = ProjectModel({"projects": self.collection})

    async def test_first_and_repeat_upload_use_same_database_id(self):
        oid = ObjectId()
        self.collection.find_one.side_effect = [
            None, {"_id": oid, "project_id": "Demo1", "id": None}
        ]
        self.collection.insert_one.return_value = InsertOneResult(oid, True)

        created = await self.model.get_project_or_create_one("Demo1")
        existing = await self.model.get_project_or_create_one("Demo1")

        self.collection.insert_one.assert_awaited_once_with({"project_id": "Demo1"})
        self.assertEqual(created.id, oid)
        self.assertEqual(existing.id, oid)

    async def test_explicit_id_uses_mongodb_alias(self):
        oid = ObjectId()
        self.collection.insert_one.return_value = InsertOneResult(oid, True)
        await self.model.create_project(Project(_id=oid, project_id="Demo2"))
        self.collection.insert_one.assert_awaited_once_with(
            {"_id": oid, "project_id": "Demo2"}
        )
