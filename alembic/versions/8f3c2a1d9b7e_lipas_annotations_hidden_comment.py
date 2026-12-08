"""document lipas_annotations.hidden

lipas_annotations.hidden really hides a Lipas place, unlike points.hidden and
routes.hidden of the virma application, which mean "pois käytöstä" (shown greyed out).
Already applied manually in production on 2026-12-08, running it again is harmless.

Revision ID: 8f3c2a1d9b7e
Revises: 27ebc1b5c13d
Create Date: 2026-12-08 20:30:00

"""
import sqlalchemy as sa

from alembic import op

revision = '8f3c2a1d9b7e'
down_revision = '27ebc1b5c13d'
branch_labels = None
depends_on = None

OLD = 'is target hidden. NULL=not set by admin'
NEW = ('Really hides the Lipas place: true or NULL (not reviewed by the admin yet) = not shown in Virma, '
       'false = shown (if class1_fi is set). Different from points.hidden/routes.hidden, which mean '
       '"pois käytöstä" (shown greyed out).')


def upgrade() -> None:
    op.alter_column('lipas_annotations', 'hidden', existing_type=sa.Boolean(), existing_nullable=True,
                    comment=NEW, existing_comment=OLD)


def downgrade() -> None:
    op.alter_column('lipas_annotations', 'hidden', existing_type=sa.Boolean(), existing_nullable=True,
                    comment=OLD, existing_comment=NEW)
