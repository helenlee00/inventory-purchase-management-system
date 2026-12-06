import csv
import io
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any

from fastapi import Response
from pydantic import BaseModel


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")  # 24.000 -> 24, 0.500 -> 0.5
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):  # also datetime
        return value.isoformat()
    return value


def csv_response(rows: Sequence[BaseModel], row_model: type[BaseModel], name: str) -> Response:
    """The rows as a CSV file download; the columns are the fields of `row_model`."""
    columns = list(row_model.model_fields)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        values = row.model_dump()
        writer.writerow([_cell(values[column]) for column in columns])
    filename = f"{name}-{date.today().isoformat()}.csv"
    return Response(
        # The BOM makes Excel open the file as UTF-8, so Vietnamese text shows correctly.
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
