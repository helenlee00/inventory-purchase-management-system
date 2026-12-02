# Quy ước API & code backend

Tài liệu này là "luật chơi" chung cho mọi endpoint. Code nền trong `src/` đã cài sẵn các quy ước này — phần dưới mô tả cách dùng. Muốn đổi quy ước nào thì thống nhất với team và sửa tài liệu này trước.

Nghiệp vụ (cái gì được phép, cái gì không) nằm ở [`docs/BUSINESS_RULES.md`](../../docs/BUSINESS_RULES.md); những gì frontend cần nằm ở [`docs/API_INTEGRATION_NOTES.md`](../../docs/API_INTEGRATION_NOTES.md). Tài liệu này chốt **hình dạng** của API; mục 9 ghi rõ chỗ nào khác đề xuất của frontend và vì sao.

## 1. URL

- Mọi endpoint nằm dưới prefix **`/api/v1`** (frontend đặt `baseURL` của axios là `http://127.0.0.1:8000/api/v1`).
- Tài nguyên dùng **danh từ số nhiều, kebab-case**: `/products`, `/goods-receipts`, `/stock-issues`.
- Lấy một bản ghi theo id: `/products/{product_id}`.
- Tài nguyên con: `/inventory/{product_id}/movements`.
- Hành động không phải CRUD: động từ đặt sau tài nguyên, dùng `POST`: `POST /goods-receipts/{receipt_id}/confirm`, `POST /products/{product_id}/deactivate`.
- Không có dấu `/` ở cuối URL.

## 2. HTTP method & status code

| Thao tác | Method | Thành công |
|---|---|---|
| Lấy danh sách | `GET /products` | `200` + `Page` |
| Lấy một bản ghi | `GET /products/{id}` | `200` |
| Tạo mới | `POST /products` | `201` + bản ghi vừa tạo |
| Cập nhật một phần | `PATCH /products/{id}` | `200` + bản ghi sau khi sửa |
| Thay thế toàn bộ | `PUT /products/{id}` | `200` (chỉ dùng khi thật sự cần) |
| Hành động (xác nhận, ngừng dùng…) | `POST /goods-receipts/{id}/confirm` | `200` + bản ghi sau khi đổi trạng thái |
| Xoá | `DELETE /products/{id}` | `204`, không có body |

Dữ liệu đã có lịch sử giao dịch (sản phẩm, nhà cung cấp…) và chứng từ đã xác nhận **không được xoá** (BR-02, BR-08): dùng `POST .../deactivate` hoặc tạo phiếu điều chỉnh thay vì `DELETE`.

| Lỗi | Status | `code` |
|---|---|---|
| Dữ liệu gửi lên sai kiểu / thiếu field | `422` | `VALIDATION_ERROR` (tự động) |
| Yêu cầu sai về nghiệp vụ | `400` | `BAD_REQUEST` |
| Chưa đăng nhập | `401` | `UNAUTHORIZED` |
| Không có quyền | `403` | `FORBIDDEN` |
| Không tìm thấy | `404` | `NOT_FOUND` |
| Trùng dữ liệu, xung đột trạng thái, không đủ tồn kho | `409` | `CONFLICT` hoặc code riêng |
| Lỗi không lường trước | `500` | `INTERNAL_SERVER_ERROR` (tự động) |

## 3. JSON

- Tên field: **snake_case** (`unit_price`, `created_at`), cả request lẫn response.
- Thời gian: ISO 8601 có múi giờ (`2026-12-02T03:15:00Z`), lưu DB dạng `timestamptz`.
- Khoá chính tên là `id`; khoá ngoại là `<bảng số ít>_id` (`warehouse_id`).
- Tiền / số lượng thập phân dùng `Decimal` (`Numeric` trong DB), không dùng `float`.
- Mỗi tài nguyên có schema riêng cho từng chiều: `ProductCreate`, `ProductUpdate`, `ProductRead`. Không trả ORM model hay field nhạy cảm (mật khẩu, …) ra ngoài.

## 4. Phân trang, lọc, sắp xếp

Query param chung cho mọi endpoint danh sách (theo đề xuất của frontend):

| Param | Ý nghĩa | Mặc định |
|---|---|---|
| `page` | Trang, bắt đầu từ 1 | `1` |
| `limit` | Số dòng mỗi trang, tối đa `100` | `20` |
| `search` | Tìm kiếm tự do | — |
| `sort_by` | Field để sắp xếp; mỗi module tự liệt kê các field cho phép | tuỳ module |
| `sort_order` | `asc` hoặc `desc` | tuỳ module |
| Lọc | Trùng tên field: `category_id`, `warehouse_id`, `status`, `date_from`, `date_to`… | — |

Ví dụ: `GET /api/v1/products?search=mouse&category_id=2&page=1&limit=10&sort_by=name&sort_order=asc`

Response của mọi endpoint danh sách:

```json
{ "items": [ ... ], "total": 135, "page": 1, "limit": 10, "total_pages": 14 }
```

Dùng sẵn trong code — `Pagination` đọc `page`/`limit`, `Page.create(...)` tự tính `total_pages` và nhận thẳng ORM object:

```python
from typing import Literal

from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder

ProductSortField = Literal["name", "sku", "created_at"]


@router.get("", response_model=Page[ProductRead])
def list_products(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    sort_by: ProductSortField = "created_at",
    sort_order: SortOrder = SortOrder.DESC,
) -> Page[ProductRead]:
    items, total = service.list_products(db, pagination, search, sort_by, sort_order)
    return Page[ProductRead].create(items, total, pagination)
```

Khai báo `sort_by` bằng `Literal[...]` để chỉ nhận đúng các field cho phép; giá trị khác tự động bị trả `422`.

## 5. Format lỗi

**Mọi** lỗi đều trả về cùng một dạng — frontend chỉ cần xử lý một kiểu:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Product not found",
    "details": { "id": 42 }
  }
}
```

- `code`: chuỗi IN_HOA cố định, frontend dựa vào đây để xử lý.
- `message`: câu mô tả cho người đọc (tiếng Anh).
- `details`: thông tin thêm, có thể `null`.

**Lỗi `422` (dữ liệu gửi lên sai)** — `details` là danh sách, mỗi phần tử chỉ đúng một ô trên form:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "items.0.quantity",
        "location": "body",
        "message": "Input should be greater than 0",
        "type": "greater_than"
      }
    ]
  }
}
```

- `field`: đường dẫn tới field trong JSON gửi lên — dấu chấm cho object lồng nhau, số cho vị trí trong mảng (`items.0.quantity` = dòng hàng đầu tiên).
- `location`: `body`, `query` hoặc `path`.

**Lỗi nghiệp vụ gắn với một field** (vd. trùng SKU) — ghi `field` trong `details` để frontend tô đỏ đúng ô:

```python
raise ConflictError("SKU already exists", details={"field": "sku"})
```

Cách trả lỗi: **raise exception trong `common/exceptions.py`**, không tự dựng `JSONResponse`, không dùng `HTTPException`:

```python
from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError

raise NotFoundError("Product not found", details={"id": product_id})
raise ConflictError("Insufficient stock", details={"available": 5, "requested": 8})
```

Cần code riêng thì tạo subclass:

```python
class InsufficientStockError(ConflictError):
    code = "INSUFFICIENT_STOCK"
    message = "Not enough stock"
```

Mỗi response đều có header `X-Request-ID` — khi báo lỗi, gửi kèm giá trị này để dễ tra log.

## 6. Cấu trúc module

Mỗi nghiệp vụ là một thư mục trong `modules/`:

```
modules/products/
├── __init__.py
├── models.py     # SQLAlchemy model (bảng)
├── schemas.py    # Pydantic schema: ProductCreate / ProductUpdate / ProductRead
├── service.py    # logic nghiệp vụ + truy vấn DB, raise AppError, commit
└── router.py     # endpoint: nhận request, gọi service, trả response
```

Nguyên tắc chia tầng:

- **router** mỏng: không chứa logic nghiệp vụ, không viết câu truy vấn.
- **service** không biết gì về HTTP (không dùng `Request`, `HTTPException`, status code).
- Service gọi `db.commit()` khi xong một thao tác; lỗi giữa chừng thì không commit, session tự rollback khi đóng.
- Module này cần dữ liệu của module khác → gọi **service** của module đó, không import router của nhau.
- Import tuyệt đối: `from warehouse_inventory_backend.modules.products import service`.

### Vai trò các thư mục ngoài `modules/`

| Thư mục | Chứa gì |
|---|---|
| `core/` | Hạ tầng của app: settings, kết nối DB, (sau này) bảo mật/JWT |
| `common/` | Thứ mọi module dùng chung: exception, error handler, schema lỗi & phân trang, mixin model |
| `middleware/` | Middleware tự viết (request id, logging, …) |
| `api/v1/` | Gom router của các module, không chứa endpoint |

### Ví dụ đầy đủ

```python
# modules/products/models.py
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from warehouse_inventory_backend.common.models import TimestampMixin
from warehouse_inventory_backend.core.database import Base


class Product(TimestampMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
```

```python
# modules/products/schemas.py
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProductSortField = Literal["name", "sku", "created_at"]


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    created_at: datetime
    updated_at: datetime
```

```python
# modules/products/service.py
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError
from warehouse_inventory_backend.common.schemas import PageParams, SortOrder
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.products.schemas import ProductCreate, ProductSortField


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Product not found", details={"id": product_id})
    return product


def list_products(
    db: Session,
    params: PageParams,
    search: str | None,
    sort_by: ProductSortField,
    sort_order: SortOrder,
) -> tuple[list[Product], int]:
    stmt = select(Product)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(Product.name.ilike(pattern) | Product.sku.ilike(pattern))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = getattr(Product, sort_by)
    order = column.desc() if sort_order is SortOrder.DESC else column.asc()
    stmt = stmt.order_by(order, Product.id).offset(params.offset).limit(params.limit)
    return list(db.scalars(stmt)), total


def create_product(db: Session, data: ProductCreate) -> Product:
    if db.scalar(select(Product.id).where(Product.sku == data.sku)) is not None:
        raise ConflictError("SKU already exists", details={"field": "sku"})
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product
```

```python
# modules/products/router.py
from fastapi import APIRouter, status

from warehouse_inventory_backend.common.schemas import Page, Pagination, SortOrder
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.products import service
from warehouse_inventory_backend.modules.products.schemas import (
    ProductCreate,
    ProductRead,
    ProductSortField,
)

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
def list_products(
    db: DbSession,
    pagination: Pagination,
    search: str | None = None,
    sort_by: ProductSortField = "created_at",
    sort_order: SortOrder = SortOrder.DESC,
) -> Page[ProductRead]:
    items, total = service.list_products(db, pagination, search, sort_by, sort_order)
    return Page[ProductRead].create(items, total, pagination)


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: DbSession) -> ProductRead:
    return ProductRead.model_validate(service.get_product(db, product_id))


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, db: DbSession) -> ProductRead:
    return ProductRead.model_validate(service.create_product(db, data))
```

### Checklist khi thêm module mới

1. Tạo thư mục `modules/<tên>/` với 4 file như trên.
2. Gắn router trong `api/v1/router.py`: `api_router.include_router(products_router)`.
3. Import models trong `migrations/env.py` để Alembic nhìn thấy bảng.
4. `uv run alembic revision --autogenerate -m "..."`, đọc lại file sinh ra, rồi `uv run alembic upgrade head`.
5. Viết test trong `tests/` (ít nhất: tạo thành công, không tìm thấy, dữ liệu sai).
6. `uv run ruff check . && uv run ruff format . && uv run pytest` trước khi tạo PR.

## 7. Database

- Tên bảng: **snake_case số nhiều** (`products`, `stock_movements`); tên cột snake_case.
- Mọi bảng nghiệp vụ kế thừa `TimestampMixin` (có `created_at`, `updated_at`).
- Tên constraint/index được đặt tự động theo `NAMING_CONVENTION` trong `core/database.py` — không tự đặt tay.
- Mọi thay đổi schema đi qua Alembic; **không sửa migration đã được merge/áp dụng**, muốn đổi thì tạo migration mới.

## 8. Code style

- Ruff là chuẩn duy nhất cho lint + format (cấu hình trong `pyproject.toml`, dòng tối đa 100 ký tự).
- Có type hint cho mọi hàm.
- Dependency của FastAPI viết theo kiểu `Annotated` (đã có sẵn `DbSession`, `Pagination`).
- Cấu hình chỉ đọc qua `get_settings()`, không đọc `os.environ` trực tiếp, không hard-code URL/mật khẩu.

## 9. Khác với đề xuất trong `API_INTEGRATION_NOTES.md`

Frontend ghi các mục này là *Pending (Backend + Frontend)*. Backend chốt như sau; frontend duyệt qua pull request.

| Mục | Frontend đề xuất | Chốt | Lý do |
|---|---|---|---|
| Đường dẫn gốc | `/api` | `/api/v1` | Có version để sau này đổi API không làm hỏng bản cũ; frontend chỉ đổi `baseURL` một lần |
| Thành công | `{ "success": true, "data": ... }` | Trả thẳng dữ liệu | HTTP status đã cho biết thành công hay không; Swagger mô tả đúng từng response |
| Danh sách | `data` + `pagination{current_page, per_page, total_items, total_pages}` | `{items, total, page, limit, total_pages}` | Đủ thông tin frontend cần, phẳng hơn; query param giữ đúng `page`, `limit`, `sort_by`, `sort_order` |
| Lỗi | `{ "success": false, "message", "errors": { "sku": "..." } }` | `{ "error": { "code", "message", "details" } }` | Có `code` để phân biệt lỗi (vd. `INSUFFICIENT_STOCK` với `CONFLICT`); lỗi theo field nằm trong `details[].field` |
| ID trong object | `product_id`, `product_name` | `id`, `name`; khoá ngoại vẫn là `product_id` | Chuẩn REST phổ biến, khỏi lặp tên tài nguyên |
| Lỗi validate | `422` tuỳ chọn | Luôn `422` cho dữ liệu sai kiểu/thiếu; `400`/`409` cho lỗi nghiệp vụ | Mặc định của FastAPI, nhất quán cho mọi endpoint |

Gợi ý phía frontend: một axios interceptor là đủ — thành công thì dùng `response.data`, lỗi thì đọc `error.response.data.error` (`code`, `message`, `details`).
