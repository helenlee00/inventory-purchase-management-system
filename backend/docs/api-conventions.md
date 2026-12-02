# Quy ước API & code backend

Tài liệu này là "luật chơi" chung cho mọi endpoint. Code nền trong `src/` đã cài sẵn các quy ước này — phần dưới mô tả cách dùng. Muốn đổi quy ước nào thì thống nhất với team và sửa tài liệu này trước.

## 1. URL

- Mọi endpoint nằm dưới prefix **`/api/v1`**.
- Tài nguyên dùng **danh từ số nhiều, kebab-case**: `/products`, `/warehouses`, `/stock-movements`.
- Lấy một bản ghi theo id: `/products/{product_id}`.
- Tài nguyên con: `/warehouses/{warehouse_id}/locations`.
- Hành động không phải CRUD: động từ đặt sau tài nguyên, dùng `POST`: `POST /stock-transfers/{transfer_id}/approve`.
- Không có dấu `/` ở cuối URL.

## 2. HTTP method & status code

| Thao tác | Method | Thành công |
|---|---|---|
| Lấy danh sách | `GET /products` | `200` + `Page` |
| Lấy một bản ghi | `GET /products/{id}` | `200` |
| Tạo mới | `POST /products` | `201` + bản ghi vừa tạo |
| Cập nhật một phần | `PATCH /products/{id}` | `200` + bản ghi sau khi sửa |
| Thay thế toàn bộ | `PUT /products/{id}` | `200` (chỉ dùng khi thật sự cần) |
| Xoá | `DELETE /products/{id}` | `204`, không có body |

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

Query param: `?page=1&size=20` (mặc định `page=1`, `size=20`, tối đa `size=100`).

Response của mọi endpoint danh sách:

```json
{ "items": [ ... ], "total": 135, "page": 1, "size": 20 }
```

Dùng sẵn trong code:

```python
from warehouse_inventory_backend.common.schemas import Page, Pagination


@router.get("", response_model=Page[ProductRead])
def list_products(db: DbSession, pagination: Pagination) -> Page[ProductRead]:
    # dùng pagination.page, pagination.size, pagination.offset
    ...
```

Lọc: query param trùng tên field (`?warehouse_id=3&status=active`), tìm kiếm tự do dùng `?search=`.
Sắp xếp: `?sort=created_at` (tăng dần), `?sort=-created_at` (giảm dần).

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
- `details`: thông tin thêm, có thể `null`. Với lỗi `422`, `details` là danh sách `{ "field", "message", "type" }`.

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

from pydantic import BaseModel, ConfigDict, Field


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
from warehouse_inventory_backend.common.schemas import PageParams
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.products.schemas import ProductCreate


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Product not found", details={"id": product_id})
    return product


def list_products(db: Session, params: PageParams) -> tuple[list[Product], int]:
    total = db.scalar(select(func.count()).select_from(Product)) or 0
    stmt = select(Product).order_by(Product.id).offset(params.offset).limit(params.size)
    return list(db.scalars(stmt)), total


def create_product(db: Session, data: ProductCreate) -> Product:
    if db.scalar(select(Product.id).where(Product.sku == data.sku)) is not None:
        raise ConflictError("SKU already exists", details={"sku": data.sku})
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product
```

```python
# modules/products/router.py
from fastapi import APIRouter, status

from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.modules.products import service
from warehouse_inventory_backend.modules.products.schemas import ProductCreate, ProductRead

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
def list_products(db: DbSession, pagination: Pagination) -> Page[ProductRead]:
    items, total = service.list_products(db, pagination)
    return Page[ProductRead](
        items=[ProductRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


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
