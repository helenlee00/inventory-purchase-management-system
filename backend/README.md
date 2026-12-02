# Warehouse Inventory Backend

Backend API của Inventory Management System for Retail Businesses.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL (psycopg 3) · pydantic-settings · uv

Đọc trước khi viết endpoint đầu tiên:

- Quy ước API (URL, status code, format lỗi, phân trang, cấu trúc module…): [docs/api-conventions.md](docs/api-conventions.md)
- Luật nghiệp vụ: [../docs/BUSINESS_RULES.md](../docs/BUSINESS_RULES.md)

## Yêu cầu

- [uv](https://docs.astral.sh/uv/) (uv tự cài Python 3.12 theo `.python-version`)
- PostgreSQL 15 trở lên đang chạy (cài kèm pgAdmin 4)

## Cài đặt lần đầu

Mọi lệnh chạy trong thư mục `backend/`.

**1. Cài dependency**

```bash
uv sync                       # tạo .venv và cài dependency (kể cả nhóm dev)
```

**2. Tạo tài khoản và database riêng cho dự án** (không dùng tài khoản `postgres`)

Trong pgAdmin: chọn **Servers → PostgreSQL → Databases → postgres → Tools → Query Tool**, chạy **từng lệnh một** (thay mật khẩu bằng mật khẩu của bạn, chỉ dùng chữ và số):

```sql
CREATE ROLE warehouse_app WITH LOGIN PASSWORD 'doi_mat_khau_nay';
```

```sql
CREATE DATABASE warehouse_inventory OWNER warehouse_app;
```

Hai lệnh phải chạy riêng — chạy chung sẽ báo lỗi *"CREATE DATABASE cannot run inside a transaction block"*.

**3. Tạo file `.env`**

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

Mở `.env`, thay `doi_mat_khau_nay` trong `DATABASE_URL` bằng mật khẩu vừa đặt. Mật khẩu có ký tự đặc biệt thì phải mã hoá: `@` → `%40`, `#` → `%23`, `:` → `%3A`, `/` → `%2F`. **Không commit file `.env`.**

**4. Kiểm tra kết nối**

```bash
uv run alembic upgrade head
```

Thấy `Context impl PostgresqlImpl` và không có lỗi là được. Báo `password authentication failed` nghĩa là mật khẩu trong `.env` không khớp với mật khẩu đã đặt ở bước 2.

Trong VS Code: chọn interpreter `backend/.venv/Scripts/python.exe` (Windows) để hết báo lỗi import.

Uv báo *"Failed to hardlink files"* là vô hại (cache của uv và project nằm khác ổ đĩa); muốn tắt hẳn thì chạy một lần `setx UV_LINK_MODE copy` rồi mở terminal mới.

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
backend/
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
