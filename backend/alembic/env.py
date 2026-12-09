from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    # disable_existing_loggers=False: alembic juga dipanggil di dalam proses aplikasi/tes (bootstrap.siapkan_database);
    # tanpa ini logger milik aplikasi ikut dimatikan.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.database import Base, DATABASE_URL
from app import models  # noqa: F401  (mendaftarkan semua tabel ke Base.metadata)

# Alamat database sama persis dengan yang dipakai aplikasi (membaca DATABASE_URL dari backend/.env; wajib MySQL).
# Tanda % digandakan karena configparser memperlakukannya sebagai awal interpolasi.
config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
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
    """Migrasi proyek ini hanya untuk MySQL (mis. drop_constraint dan ALTER ... MODIFY khas MySQL).

    app.database sudah menolak alamat non-MySQL saat diimpor; pemeriksaan ini lapisan kedua bila env.py dipakai
    dengan koneksi lain.
    """
    if nama_dialek not in ("mysql", "mariadb"):
        raise RuntimeError(
            f"Migrasi Alembic proyek ini hanya untuk MySQL, bukan '{nama_dialek}'. "
            "Isi DATABASE_URL di backend/.env dengan alamat MySQL (mysql+pymysql://USER:SANDI@HOST:3306/NAMA_DATABASE)."
        )


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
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
