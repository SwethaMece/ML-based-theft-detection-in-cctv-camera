from datetime import datetime, timezone
import re
from typing import Any

from bson import ObjectId

from app.db.mongo import get_db


class DetectionLogRepository:
    collection_name = "detection_logs"

    @staticmethod
    def _serialize(doc: dict[str, Any]) -> dict[str, Any]:
        serialized = dict(doc)
        if "_id" in serialized:
            serialized["_id"] = str(serialized["_id"])
        created_at = serialized.get("created_at")
        if isinstance(created_at, datetime):
            serialized["created_at"] = created_at.isoformat()
        return serialized

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        db = get_db()
        doc = dict(payload)
        created_at = doc.get("created_at")
        if isinstance(created_at, str):
            try:
                doc["created_at"] = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            except ValueError:
                doc["created_at"] = datetime.now(timezone.utc)
        elif not isinstance(created_at, datetime):
            doc["created_at"] = datetime.now(timezone.utc)
        result = await db[self.collection_name].insert_one(doc)
        doc["_id"] = result.inserted_id
        return self._serialize(doc)

    async def list_recent(self, limit: int = 50, owner_id: str | None = None) -> list[dict[str, Any]]:
        db = get_db()
        query: dict[str, Any] = {}
        if owner_id:
            query["owner_id"] = owner_id
        cursor = db[self.collection_name].find(query).sort("created_at", -1).limit(limit)
        docs: list[dict[str, Any]] = []
        async for doc in cursor:
            docs.append(self._serialize(doc))
        return docs


class UserRepository:
    collection_name = "users"

    @staticmethod
    def _serialize(doc: dict[str, Any]) -> dict[str, Any]:
        serialized = dict(doc)
        if "_id" in serialized:
            serialized["_id"] = str(serialized["_id"])
        created_at = serialized.get("created_at")
        if isinstance(created_at, datetime):
            serialized["created_at"] = created_at.isoformat()
        return serialized

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        db = get_db()
        doc = dict(payload)
        doc["created_at"] = datetime.now(timezone.utc)
        result = await db[self.collection_name].insert_one(doc)
        doc["_id"] = result.inserted_id
        return self._serialize(doc)

    async def find_by_email(self, email: str) -> dict[str, Any] | None:
        db = get_db()
        normalized = email.strip()
        doc = await db[self.collection_name].find_one({"email": {"$regex": f"^{re.escape(normalized)}$", "$options": "i"}})
        return self._serialize(doc) if doc else None

    async def find_by_id(self, user_id: str) -> dict[str, Any] | None:
        db = get_db()
        if not ObjectId.is_valid(user_id):
            return None
        doc = await db[self.collection_name].find_one({"_id": ObjectId(user_id)})
        return self._serialize(doc) if doc else None

    async def update_password_hash(self, user_id: str, password_hash: str) -> None:
        db = get_db()
        if not ObjectId.is_valid(user_id):
            return
        await db[self.collection_name].update_one({"_id": ObjectId(user_id)}, {"$set": {"password_hash": password_hash}})

    async def update_phone_number(self, user_id: str, phone_number: str) -> None:
        if not ObjectId.is_valid(user_id):
            return
        await get_db()[self.collection_name].update_one({"_id": ObjectId(user_id)}, {"$set": {"phone_number": phone_number}})

    async def update_telegram_chat_id(self, user_id: str, telegram_chat_id: str) -> None:
        if not ObjectId.is_valid(user_id):
            return
        await get_db()[self.collection_name].update_one({"_id": ObjectId(user_id)}, {"$set": {"telegram_chat_id": telegram_chat_id}})
