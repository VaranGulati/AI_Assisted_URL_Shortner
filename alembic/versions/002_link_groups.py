# [TRACE: ADDED] Handcrafted Alembic migration script to add groups table and link it to urls in Phase 2.
"""Add groups table and link groups to urls.

Revision ID: 002_link_groups
Revises: 001_initial
Create Date: 2026-06-27 15:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '002_link_groups'
down_revision: str | None = '001_initial'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create groups table
    op.create_table(
        "groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_groups_user_id", "groups", ["user_id"])
    op.create_index("ix_groups_user_id_name", "groups", ["user_id", "name"], unique=True)

    # 2. Add group_id column to urls table
    op.add_column("urls", sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_urls_group_id_groups",
        "urls",
        "groups",
        ["group_id"],
        ["id"],
        ondelete="SET NULL"
    )
    op.create_index("ix_urls_group_id", "urls", ["group_id"])


def downgrade() -> None:
    op.drop_index("ix_urls_group_id", table_name="urls")
    op.drop_constraint("fk_urls_group_id_groups", "urls", type_="foreignkey")
    op.drop_column("urls", "group_id")
    op.drop_table("groups")
