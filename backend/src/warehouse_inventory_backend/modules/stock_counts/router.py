from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.auth.dependencies import require_permission
from warehouse_inventory_backend.modules.stock_counts import service
from warehouse_inventory_backend.modules.stock_counts.models import CountStatus
from warehouse_inventory_backend.modules.stock_counts.schemas import (
    AttachmentRead,
    StockCountCreate,
    StockCountRead,
    StockCountUpdate,
)
from warehouse_inventory_backend.modules.users.models import User

# Reading needs INVENTORY_VIEW (WH and MGR: the manager adjusts stock from counts).
# Creating, counting, photos, submitting and cancelling need STOCK_COUNT_MANAGE (WH).
router = APIRouter(
    prefix="/stock-counts",
    tags=["stock-counts"],
    dependencies=[Depends(require_permission("INVENTORY_VIEW"))],
)
CountManager = Annotated[User, Depends(require_permission("STOCK_COUNT_MANAGE"))]


@router.get("", response_model=Page[StockCountRead], summary="List stock counts")
def list_counts(
    db: DbSession,
    pagination: Pagination,
    product_id: int | None = None,
    status: CountStatus | None = None,
    adjusted: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Page[StockCountRead]:
    items, total = service.list_counts(
        db, pagination, product_id, status, adjusted, date_from, date_to
    )
    return Page[StockCountRead].create(items, total, pagination)


@router.get("/{count_id}", response_model=StockCountRead, summary="Get one stock count")
def get_count(count_id: int, db: DbSession) -> StockCountRead:
    return StockCountRead.model_validate(service.get_count(db, count_id))


@router.post(
    "",
    response_model=StockCountRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start a count (one line per product, nothing counted yet)",
)
def create_count(data: StockCountCreate, db: DbSession, user: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.create_count(db, data, user.id))


@router.patch(
    "/{count_id}",
    response_model=StockCountRead,
    summary="Save counted quantities of a draft count",
)
def update_count(
    count_id: int, data: StockCountUpdate, db: DbSession, _: CountManager
) -> StockCountRead:
    return StockCountRead.model_validate(service.update_count(db, count_id, data))


@router.post(
    "/{count_id}/complete",
    response_model=StockCountRead,
    summary="Submit the count (stock does not change)",
)
def complete_count(count_id: int, db: DbSession, user: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.complete_count(db, count_id, user.id))


@router.post(
    "/{count_id}/cancel",
    response_model=StockCountRead,
    summary="Cancel a draft count",
)
def cancel_count(count_id: int, db: DbSession, _: CountManager) -> StockCountRead:
    return StockCountRead.model_validate(service.cancel_count(db, count_id))


@router.post(
    "/{count_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Attach a photo as evidence to a draft count (PNG, JPEG or WebP, max 5 MB)",
)
def add_attachment(
    count_id: int,
    db: DbSession,
    user: CountManager,
    file: Annotated[UploadFile, File(description="PNG, JPEG or WebP photo, up to 5 MB")],
    caption: Annotated[str | None, Form(max_length=200)] = None,
) -> AttachmentRead:
    # Read one byte more than allowed: enough to know the file is too big.
    data = file.file.read(service.MAX_ATTACHMENT_BYTES + 1)
    attachment = service.add_attachment(db, count_id, data, file.filename, caption, user.id)
    return AttachmentRead.model_validate(attachment)


@router.get(
    "/{count_id}/attachments/{attachment_id}",
    response_class=Response,
    responses={200: {"content": {"image/*": {}}, "description": "The photo"}},
    summary="Download a photo of a count",
)
def get_attachment(count_id: int, attachment_id: int, db: DbSession) -> Response:
    attachment = service.get_attachment(db, count_id, attachment_id)
    return Response(
        content=attachment.data,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(attachment.file_name)}",
            "Cache-Control": "private, max-age=3600",
            # Only ever shown as an image, never run as a page.
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@router.delete(
    "/{count_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a photo from a draft count",
)
def delete_attachment(count_id: int, attachment_id: int, db: DbSession, _: CountManager) -> None:
    service.delete_attachment(db, count_id, attachment_id)
