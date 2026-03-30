# response_models.py

from pydantic import BaseModel, Field
from typing import Optional

class Reference(BaseModel):
    title: str = Field(..., description="The title of the paper")
    authors: Optional[str] = Field(None, description="The author(s) of the paper")
    year: Optional[int] = Field(None, description="The publishing year of the paper")
    citation: Optional[str] = Field(None, description="The citation of the paper or where to find it, DOI etc.")
    url: Optional[str] = Field(None, description="URL of the paper (e.g., arXiv link, ResearchGate link, ScienceDirect link, IEEE link). Prefer a link that accesses the pdf directly.", pattern=r'^https?://')

class ReferenceList(BaseModel):
    references: list[Reference] = Field(..., description="List of references")
