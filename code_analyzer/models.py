from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class FunctionInfo(BaseModel):
    name: str
    file_path: str
    line_number: int = 0
    calls: list[str] = []
    docstring: Optional[str] = None


class PropertyInfo(BaseModel):
    name: str
    type_annotation: Optional[str] = None
    default_value: Optional[str] = None


class ClassInfo(BaseModel):
    name: str
    file_path: str
    bases: list[str] = []
    properties: list[PropertyInfo] = []
    methods: list[FunctionInfo] = []
    docstring: Optional[str] = None


class FileAnalysis(BaseModel):
    path: str
    imports: list[str] = []
    functions: list[FunctionInfo] = []
    classes: list[ClassInfo] = []
    snippet: Optional[str] = None
