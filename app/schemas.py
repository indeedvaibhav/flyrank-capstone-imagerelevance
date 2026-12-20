from typing import Literal
from pydantic import BaseModel,ConfigDict,Field

Category=Literal["fox","wolf","dog","bear","deer"]
class ImageTags(BaseModel):
    model_config=ConfigDict(extra="forbid")
    subject:str=Field(min_length=2,max_length=100)
    category:Category
    attributes:list[str]=Field(min_length=1,max_length=12)
    caption:str=Field(min_length=8,max_length=500)
    confidence:float=Field(ge=0,le=1)

class PostCreate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str|None=Field(default=None,pattern=r"^[a-z0-9-]{2,100}$")
    title:str=Field(min_length=3,max_length=200)
    body:str=Field(min_length=10,max_length=10000)

class ReviewCreate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    decision:Literal["approve","reject"]
    note:str=Field(default="",max_length=500)

