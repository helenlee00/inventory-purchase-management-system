from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from warehouse_inventory_backend.core.config import get_settings
from warehouse_inventory_backend.core.database import Base
from warehouse_inventory_backend.modules.audit_logs import models as audit_logs_models  # noqa: F401
from warehouse_inventory_backend.modules.categories import models as categories_models  # noqa: F401
from warehouse_inventory_backend.modules.goods_receipts import models as goods_receipts_models  # noqa: F401
from warehouse_inventory_backend.modules.inventory import models as inventory_models  # noqa: F401
from warehouse_inventory_backend.modules.password_resets import models as password_resets_models  # noqa: F401
from warehouse_inventory_backend.modules.products import models as products_models  # noqa: F401
from warehouse_inventory_backend.modules.stock_adjustments import models as stock_adjustments_models  # noqa: F401
from warehouse_inventory_backend.modules.stock_counts import models as stock_counts_models  # noqa: F401
from warehouse_inventory_backend.modules.stock_issues import models as stock_issues_models  # noqa: F401
from warehouse_inventory_backend.modules.suppliers import models as suppliers_models  # noqa: F401

# Import every module's models here so autogenerate can see their tables (one line per module).
from warehouse_inventory_backend.modules.users import models as users_models  # noqa: F401
from warehouse_inventory_backend.modules.warehouses import models as warehouses_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Single source of truth for the database URL: the app settings (DATABASE_URL).
# "%" is escaped because Alembic's config uses configparser interpolation.
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of connecting (`alembic upgrade head --sql`)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
