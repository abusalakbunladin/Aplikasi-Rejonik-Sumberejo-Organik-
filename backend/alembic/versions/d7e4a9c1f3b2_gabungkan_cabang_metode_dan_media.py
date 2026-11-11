from typing import Sequence, Union


revision: str = "d7e4a9c1f3b2"
down_revision: Union[str, Sequence[str], None] = ("93c23db01dd4", "c3a1e5d7b9f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
