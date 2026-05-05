from pydantic import BaseModel
from typing import List, Optional

class RefRange(BaseModel):
    low: float
    high: float

class NormalizedTest(BaseModel):
    name: str
    value: float
    unit: str
    status: str
    ref_range: Optional[RefRange] = None

class FinalOutput(BaseModel):
    tests: List[NormalizedTest]
    summary: str
    status: str
    confidence: float

class ErrorOutput(BaseModel):
    status: str
    reason: str