from pydantic import BaseModel


class RepoSummary(BaseModel):
    summary: str
    technologies: list[str]
    structure: str
