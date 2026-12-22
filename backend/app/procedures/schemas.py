"""Pydantic response models for the university procedures."""

from pydantic import BaseModel, Field


# One service in the catalog.
class Procedure(BaseModel):
    """`aliases` are other names students use for the service, in English or Arabic."""

    slug: str = Field(examples=["transcript-request"])
    title: str = Field(examples=["Transcript Request"])
    category: str = Field(examples=["University Documents"])
    aliases: list[str] = Field(examples=[["Official transcript", "academic transcript"]])


# One service with its full guide.
class ProcedureDetail(Procedure):
    """`content` is the guide in Markdown, without its title, category and other names."""

    content: str
