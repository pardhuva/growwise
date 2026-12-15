from pydantic import BaseModel


class TeachingHealthResponse(BaseModel):
    """Sanitized availability status for the local AI teaching runtime."""

    status: str
    available: bool
    model: str
    model_available: bool
