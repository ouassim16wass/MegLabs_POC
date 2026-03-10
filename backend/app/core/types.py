import uuid
from sqlalchemy import String, TypeDecorator


class GUID(TypeDecorator):
    """Platform-independent GUID type. Uses String(36) for SQLite, native UUID for PostgreSQL."""

    impl = String
    cache_ok = True

    def __init__(self):
        super().__init__(length=36)

    def process_bind_param(self, value, dialect):
        if value is not None:
            return str(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return str(value)
        return value


def generate_uuid():
    return str(uuid.uuid4())
