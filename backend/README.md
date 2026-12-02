# Warehouse Inventory Backend

Backend API của Warehouse Inventory Management System.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL (psycopg 3) · pydantic-settings · uv

Quy ước viết API (URL, status code, format lỗi, phân trang, cấu trúc module…): xem [docs/api-conventions.md](docs/api-conventions.md). **Đọc trước khi viết endpoint đầu tiên.**

## Yêu cầu

- [uv](https://docs.astral.sh/uv/) (uv tự cài Python 3.12 theo `.python-version`)
- PostgreSQL đang chạy, đã tạo database (mặc định: `warehouse_inventory`)

## Cài đặt

```bash
uv sync                       # tạo .venv và cài dependency (kể cả nhóm dev)
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

Sửa `DATABASE_URL` trong `.env` cho đúng máy của bạn. Không commit file `.env`.

Trong VS Code: chọn interpreter `warehouse-inventory-backend/.venv/Scripts/python.exe` (Windows) để hết báo lỗi import.

## Chạy

```bash
uv run fastapi dev            # http://127.0.0.1:8000  (auto-reload)
```

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: `GET /api/v1/health`

Entrypoint được khai báo trong `pyproject.toml` (`[tool.fastapi]`), không cần truyền đường dẫn file.

## Migration (Alembic)

URL database lấy từ `DATABASE_URL` trong `.env`, giống app.

```bash
uv run alembic revision --autogenerate -m "create products table"   # tạo migration
uv run alembic upgrade head                                          # áp dụng
uv run alembic downgrade -1                                          # lùi 1 bước
```

Luôn đọc lại file migration được sinh ra trước khi commit.

## Kiểm tra code

```bash
uv run pytest                 # test
uv run ruff check .           # lint   (thêm --fix để tự sửa)
uv run ruff format .          # format
```

Chạy cả ba trước khi tạo pull request.

## Cấu trúc thư mục

```
warehouse-inventory-backend/
├── src/warehouse_inventory_backend/
│   ├── main.py            # tạo FastAPI app, gắn middleware, error handler, router
│   ├── api/v1/router.py   # gom router của các module dưới /api/v1
│   ├── core/              # hạ tầng: config.py (settings), database.py (engine, session, Base)
│   ├── common/            # dùng chung: exceptions, error handlers, schemas (lỗi, phân trang), mixins
│   ├── middleware/        # middleware tự viết (request id, ...)
│   └── modules/           # mỗi nghiệp vụ một thư mục: router, schemas, models, service
├── migrations/            # Alembic (env.py, versions/)
├── tests/
├── docs/
├── alembic.ini
├── .env.example
└── pyproject.toml
```
