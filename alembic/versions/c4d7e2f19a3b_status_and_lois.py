"""LIPAS status of sports places, LIPAS locations of interest (LOI)

* lipas.status: the LIPAS status of the place. Drafts (planning) are never imported.
* lipas_loi, lipas_loi_annotations: LIPAS LOIs (points only) with their Virma classification.

The views that show these in Virma are in sql/2026-12-08c_status_and_lois_views.sql
(database_custom_rules.sql), they are not managed here.

Revision ID: c4d7e2f19a3b
Revises: 8f3c2a1d9b7e
Create Date: 2026-12-08 21:00:00

"""
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = 'c4d7e2f19a3b'
down_revision = '8f3c2a1d9b7e'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('lipas', sa.Column(
        'status', sa.String(), nullable=True,
        comment='LIPAS status: active, out-of-service-temporarily, out-of-service-permanently, incorrect-data. '
                'planning (drafts) is never imported. NULL = not synced yet'))

    op.create_table('lipas_loi',
    sa.Column('loi_id', postgresql.UUID(as_uuid=False), nullable=False, comment='LIPAS LOI id'),
    sa.Column('last_modified', sa.DateTime(), nullable=False, comment='event-date from LIPAS'),
    sa.Column('loi_type', sa.String(), nullable=False, comment='LIPAS loi-type, e.g. parking-spot'),
    sa.Column('loi_category', sa.String(), nullable=True, comment='LIPAS loi-category'),
    sa.Column('name_fi', sa.String(), nullable=True, comment='name, many LOIs have none'),
    sa.Column('info_fi', sa.String(), nullable=True, comment='LIPAS description'),
    sa.Column('www_picture', sa.String(), nullable=True, comment='first image of the LOI in LIPAS'),
    sa.Column('status', sa.String(), nullable=False, comment='LIPAS status, only active LOIs are imported'),
    # the srid has to match the EPSG setting of the importer
    sa.Column('geom', geoalchemy2.types.Geometry(geometry_type='POINT', srid=3067, dimension=2, spatial_index=False,
                                                 from_text='ST_GeomFromEWKT', name='geometry', nullable=False),
              nullable=False, comment='point geometry'),
    sa.Column('gid', sa.Integer(), server_default=sa.text("nextval('public.virma_gid_generator'::regclass)"),
              nullable=False, comment='virma gid for uniqueness across all tables'),
    sa.PrimaryKeyConstraint('loi_id'),
    comment='LIPAS locations of interest (LOI), points only. Polygon LOIs are not imported.'
    )
    op.create_index('idx_lipas_loi_geom', 'lipas_loi', ['geom'], unique=False, postgresql_using='gist')
    op.create_index('lipas_loi_gid_idx', 'lipas_loi', ['gid'], unique=True)
    op.create_index('lipas_loi_type_idx', 'lipas_loi', ['loi_type'], unique=False)

    op.create_table('lipas_loi_annotations',
    sa.Column('loi_id', postgresql.UUID(as_uuid=False), nullable=False),
    sa.Column('class1_fi', sa.String(), nullable=True, comment='virma class1'),
    sa.Column('class2_fi', sa.String(), nullable=True, comment='virma class2'),
    sa.Column('admin_notes', sa.String(), nullable=True),
    sa.Column('hidden', sa.Boolean(), nullable=True,
              comment='Same as lipas_annotations.hidden: true or NULL (not reviewed by the admin yet) = not shown '
                      'in Virma, false = shown (if class1_fi is set).'),
    sa.ForeignKeyConstraint(['class1_fi'], ['class1.class1_fi'], ),
    sa.ForeignKeyConstraint(['class2_fi'], ['class2.class2_fi'], ),
    sa.ForeignKeyConstraint(['loi_id'], ['lipas_loi.loi_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('loi_id')
    )


def downgrade() -> None:
    op.drop_table('lipas_loi_annotations')
    op.drop_index('lipas_loi_type_idx', table_name='lipas_loi')
    op.drop_index('lipas_loi_gid_idx', table_name='lipas_loi')
    op.drop_index('idx_lipas_loi_geom', table_name='lipas_loi', postgresql_using='gist')
    op.drop_table('lipas_loi')
    op.drop_column('lipas', 'status')
