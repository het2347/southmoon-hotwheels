from datetime import datetime
from bson import ObjectId
from flask import jsonify


def serialize_value(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat() + ("Z" if value.tzinfo is None else "")
    if isinstance(value, list):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            key = "id" if k == "_id" else k
            result[key] = serialize_value(v)
        return result
    return value


def ok(data=None, message: str | None = None, status: int = 200, meta: dict | None = None):
    payload = {"success": True}
    if message:
        payload["message"] = message
    if data is not None:
        payload["data"] = serialize_value(data)
    if meta:
        payload["meta"] = serialize_value(meta)
    return jsonify(payload), status


def fail(message: str, status: int = 400, errors: dict | None = None, code: str | None = None):
    payload = {"success": False, "message": message}
    if code:
        payload["code"] = code
    if errors:
        payload["errors"] = errors
    return jsonify(payload), status
