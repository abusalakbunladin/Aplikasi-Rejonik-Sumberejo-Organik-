from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.database import Base, DATABASE_URL
from app import models

config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def _wajib_mysql(nama_dialek: str) -> None:
    if nama_dialek not in ("mysql", "mariadb"):
        raise RuntimeError(
            f"Migrasi Alembic proyek ini hanya untuk MySQL, bukan '{nama_dialek}'. "
            "Isi DATABASE_URL di backend/.env dengan alamat MySQL (mysql+pymysql://USER:SANDI@HOST:3306/NAMA_DATABASE)."
        )


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        _wajib_mysql(connection.dialect.name)
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
