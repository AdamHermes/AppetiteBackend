from pydantic import BaseModel, Field, validator
from typing import Optional, List

class Ingredient(BaseModel):
    name: str = Field(..., description="Ingredient name, e.g. 'Sugar'")
    quantity: Optional[str] = Field(None, description="Free-form amount, e.g. '2 tbsp'")

class RecipeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=140)
    description: Optional[str] = Field(None, max_length=2000)
    category: Optional[str] = None
    area: Optional[str] = None
    minutes: Optional[int] = Field(30, ge=1, le=24*60)
    tags: Optional[List[str]] = Field(default_factory=list)
    images: Optional[List[str]] = Field(default_factory=list)
    ingredients: Optional[List[Ingredient]] = Field(default_factory=list)
    steps: Optional[List[str]] = Field(default_factory=list)

    @validator("tags", "images", "steps", pre=True)
    def default_empty_list(cls, v):
        return v or []

    @validator("name")
    def strip_name(cls, v: str):
        s = v.strip()
        if not s:
            raise ValueError("name cannot be empty")
        return s
