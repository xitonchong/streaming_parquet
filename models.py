from pydantic import BaseModel
from typing import Optional
from enum import Enum


class SortDirection(str, Enum):
    asc = "asc"
    desc = "desc"


class SortItem(BaseModel):
    colId: str
    sort: SortDirection


class TextFilterType(str, Enum):
    contains = "contains"
    notContains = "notContains"
    equals = "equals"
    notEqual = "notEqual"
    startsWith = "startsWith"
    endsWith = "endsWith"
    blank = "blank"
    notBlank = "notBlank"


class NumberFilterType(str, Enum):
    equals = "equals"
    notEqual = "notEqual"
    lessThan = "lessThan"
    lessThanOrEqual = "lessThanOrEqual"
    greaterThan = "greaterThan"
    greaterThanOrEqual = "greaterThanOrEqual"
    inRange = "inRange"
    blank = "blank"
    notBlank = "notBlank"


class FilterCondition(BaseModel):
    type: str
    filter: Optional[str | int | float] = None
    filterTo: Optional[str | int | float] = None  # for "inRange"


class ColumnFilter(BaseModel):
    filterType: str = "text"  # "text", "number", "date"
    type: Optional[str] = None  # Single condition type
    filter: Optional[str | int | float] = None  # Single condition value
    filterTo: Optional[str | int | float] = None  # for "inRange"
    operator: Optional[str] = None  # "AND", "OR" for combined conditions
    conditions: Optional[list[FilterCondition]] = None  # Multiple conditions


class DataRequest(BaseModel):
    page: int = 1
    pageSize: int = 100
    filterModel: Optional[dict[str, ColumnFilter]] = None
    sortModel: Optional[list[SortItem]] = None
