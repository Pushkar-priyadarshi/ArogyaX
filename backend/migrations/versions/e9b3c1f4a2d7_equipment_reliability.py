"""equipment_reliability

Adds the technician role and all equipment reliability / inspection /
quarantine / QR / recall / instrument tables.

Revision ID: e9b3c1f4a2d7
Revises: c7f2a1d9e3b4
Create Date: 2026-12-27 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'e9b3c1f4a2d7'
down_revision = 'c7f2a1d9e3b4'
branch_labels = None
depends_on = None


def _timestamps():
    return [
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    ]


def upgrade():
    # 1) Technician role on users (kept separate from seller/NGO verification).
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.alter_column(
            'role',
            existing_type=sa.Enum('USER', 'ADMIN', name='user_role'),
            type_=sa.Enum('USER', 'ADMIN', 'TECHNICIAN', name='user_role'),
            existing_nullable=False,
        )

    op.create_table(
        'equipment_instruments',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('instrument_type', sa.String(length=120), nullable=False),
        sa.Column('serial_number', sa.String(length=120), nullable=False),
        sa.Column('calibration_due_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_by', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'equipment_inspection_templates',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('category_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('tests_json', sa.Text(), nullable=False),
        sa.Column('weights_json', sa.Text(), nullable=False),
        sa.Column('expected_accessories_json', sa.Text(), nullable=False),
        sa.Column('validity_days', sa.Integer(), nullable=False),
        sa.Column('inspection_mandatory', sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category_id'),
    )
    op.create_index('ix_equipment_inspection_templates_category_id', 'equipment_inspection_templates', ['category_id'], unique=True)

    op.create_table(
        'equipment_profiles',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_uid', sa.String(length=64), nullable=False),
        sa.Column('listing_id', sa.String(length=64), nullable=True),
        sa.Column('owner_id', sa.String(length=64), nullable=False),
        sa.Column('category_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=180), nullable=False),
        sa.Column('manufacturer', sa.String(length=160), nullable=False),
        sa.Column('model_number', sa.String(length=120), nullable=False),
        sa.Column('serial_number', sa.String(length=120), nullable=False),
        sa.Column('purchase_date', sa.Date(), nullable=True),
        sa.Column('usage_history', sa.Text(), nullable=False),
        sa.Column('accessories', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('verification_level', sa.String(length=32), nullable=False),
        sa.Column('reliability_score', sa.Float(), nullable=True),
        sa.Column('score_breakdown_json', sa.Text(), nullable=False),
        sa.Column('last_verified_at', sa.DateTime(), nullable=True),
        sa.Column('next_inspection_due_at', sa.DateTime(), nullable=True),
        sa.Column('quarantine_reason', sa.Text(), nullable=False),
        sa.Column('quarantined_at', sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(['listing_id'], ['listings.id']),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('equipment_uid'),
        sa.UniqueConstraint('listing_id'),
    )
    op.create_index('ix_equipment_profiles_equipment_uid', 'equipment_profiles', ['equipment_uid'], unique=True)
    op.create_index('ix_equipment_profiles_listing_id', 'equipment_profiles', ['listing_id'], unique=True)
    op.create_index('ix_equipment_profiles_owner_id', 'equipment_profiles', ['owner_id'], unique=False)
    op.create_index('ix_equipment_profiles_category_id', 'equipment_profiles', ['category_id'], unique=False)
    op.create_index('ix_equipment_profiles_status', 'equipment_profiles', ['status'], unique=False)

    op.create_table(
        'equipment_qr_codes',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('token', sa.String(length=80), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('equipment_id'),
        sa.UniqueConstraint('token'),
    )
    op.create_index('ix_equipment_qr_codes_token', 'equipment_qr_codes', ['token'], unique=True)

    op.create_table(
        'equipment_technicians',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.String(length=64), nullable=False),
        sa.Column('qualification', sa.String(length=255), nullable=False),
        sa.Column('certification_body', sa.String(length=200), nullable=False),
        sa.Column('license_number', sa.String(length=120), nullable=False),
        sa.Column('years_experience', sa.Integer(), nullable=False),
        sa.Column('specializations', sa.String(length=255), nullable=False),
        sa.Column('service_area', sa.String(length=160), nullable=False),
        sa.Column('bio', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('reviewed_by', sa.String(length=64), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('admin_notes', sa.Text(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.ForeignKeyConstraint(['reviewed_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_equipment_technicians_user_id', 'equipment_technicians', ['user_id'], unique=True)
    op.create_index('ix_equipment_technicians_status', 'equipment_technicians', ['status'], unique=False)

    op.create_table(
        'equipment_technician_documents',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('technician_id', sa.String(length=64), nullable=False),
        sa.Column('doc_type', sa.String(length=40), nullable=False),
        sa.Column('doc_path', sa.String(length=400), nullable=False),
        sa.Column('original_name', sa.String(length=200), nullable=False),
        sa.Column('mime', sa.String(length=80), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['technician_id'], ['equipment_technicians.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_technician_documents_technician_id', 'equipment_technician_documents', ['technician_id'], unique=False)

    op.create_table(
        'equipment_inspections',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('template_id', sa.String(length=64), nullable=True),
        sa.Column('requested_by', sa.String(length=64), nullable=False),
        sa.Column('technician_id', sa.String(length=64), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('round', sa.Integer(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('ai_report_json', sa.Text(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(), nullable=True),
        sa.Column('reviewed_by', sa.String(length=64), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('admin_notes', sa.Text(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['template_id'], ['equipment_inspection_templates.id']),
        sa.ForeignKeyConstraint(['requested_by'], ['users.id']),
        sa.ForeignKeyConstraint(['technician_id'], ['users.id']),
        sa.ForeignKeyConstraint(['reviewed_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_inspections_equipment_id', 'equipment_inspections', ['equipment_id'], unique=False)
    op.create_index('ix_equipment_inspections_technician_id', 'equipment_inspections', ['technician_id'], unique=False)
    op.create_index('ix_equipment_inspections_status', 'equipment_inspections', ['status'], unique=False)
    op.create_index('ix_equipment_inspections_created_at', 'equipment_inspections', ['created_at'], unique=False)

    op.create_table(
        'equipment_attachments',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=True),
        sa.Column('uploaded_by', sa.String(length=64), nullable=False),
        sa.Column('kind', sa.String(length=32), nullable=False),
        sa.Column('path', sa.String(length=400), nullable=False),
        sa.Column('original_name', sa.String(length=200), nullable=False),
        sa.Column('mime', sa.String(length=80), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_attachments_equipment_id', 'equipment_attachments', ['equipment_id'], unique=False)
    op.create_index('ix_equipment_attachments_inspection_id', 'equipment_attachments', ['inspection_id'], unique=False)

    op.create_table(
        'equipment_maintenance',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('event_type', sa.String(length=24), nullable=False),
        sa.Column('service_date', sa.Date(), nullable=True),
        sa.Column('provider', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('components_replaced', sa.Text(), nullable=False),
        sa.Column('report_attachment_id', sa.String(length=64), nullable=True),
        sa.Column('recorded_by', sa.String(length=64), nullable=False),
        sa.Column('recorded_role', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['report_attachment_id'], ['equipment_attachments.id']),
        sa.ForeignKeyConstraint(['recorded_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_maintenance_equipment_id', 'equipment_maintenance', ['equipment_id'], unique=False)

    op.create_table(
        'equipment_test_results',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=False),
        sa.Column('test_code', sa.String(length=80), nullable=False),
        sa.Column('test_name', sa.String(length=200), nullable=False),
        sa.Column('test_type', sa.String(length=20), nullable=False),
        sa.Column('expected_value', sa.String(length=255), nullable=False),
        sa.Column('actual_value', sa.String(length=255), nullable=False),
        sa.Column('unit', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('is_critical', sa.Boolean(), nullable=False),
        sa.Column('is_mandatory', sa.Boolean(), nullable=False),
        sa.Column('evidence_attachment_id', sa.String(length=64), nullable=True),
        sa.Column('remarks', sa.Text(), nullable=False),
        sa.Column('tested_at', sa.DateTime(), nullable=True),
        sa.Column('instrument_id', sa.String(length=64), nullable=True),
        sa.Column('instrument_name', sa.String(length=160), nullable=False),
        sa.Column('instrument_serial', sa.String(length=120), nullable=False),
        sa.Column('calibration_due_at', sa.DateTime(), nullable=True),
        sa.Column('round', sa.Integer(), nullable=False),
        sa.Column('created_by', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.ForeignKeyConstraint(['evidence_attachment_id'], ['equipment_attachments.id']),
        sa.ForeignKeyConstraint(['instrument_id'], ['equipment_instruments.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_test_results_inspection_id', 'equipment_test_results', ['inspection_id'], unique=False)
    op.create_index('ix_equipment_test_results_test_code', 'equipment_test_results', ['test_code'], unique=False)
    op.create_index('ix_equipment_test_results_status', 'equipment_test_results', ['status'], unique=False)

    op.create_table(
        'equipment_certificates',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=True),
        sa.Column('cert_type', sa.String(length=40), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('file_attachment_id', sa.String(length=64), nullable=True),
        sa.Column('issued_by', sa.String(length=64), nullable=True),
        sa.Column('issued_at', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.ForeignKeyConstraint(['file_attachment_id'], ['equipment_attachments.id']),
        sa.ForeignKeyConstraint(['issued_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_certificates_equipment_id', 'equipment_certificates', ['equipment_id'], unique=False)

    op.create_table(
        'equipment_safety_alerts',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('manufacturer', sa.String(length=160), nullable=False),
        sa.Column('model_pattern', sa.String(length=160), nullable=False),
        sa.Column('serial_start', sa.String(length=120), nullable=False),
        sa.Column('serial_end', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('source_name', sa.String(length=200), nullable=False),
        sa.Column('source_url', sa.String(length=400), nullable=False),
        sa.Column('publication_date', sa.Date(), nullable=True),
        sa.Column('severity', sa.String(length=16), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('created_by', sa.String(length=64), nullable=False),
        sa.Column('verified_by', sa.String(length=64), nullable=True),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.ForeignKeyConstraint(['verified_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_safety_alerts_status', 'equipment_safety_alerts', ['status'], unique=False)

    op.create_table(
        'equipment_reliability_scores',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=True),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('breakdown_json', sa.Text(), nullable=False),
        sa.Column('verification_level', sa.String(length=32), nullable=False),
        sa.Column('calculated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_reliability_scores_equipment_id', 'equipment_reliability_scores', ['equipment_id'], unique=False)
    op.create_index('ix_equipment_reliability_scores_inspection_id', 'equipment_reliability_scores', ['inspection_id'], unique=False)

    op.create_table(
        'equipment_quarantine_events',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=True),
        sa.Column('failed_test_code', sa.String(length=80), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('triggered_by', sa.String(length=64), nullable=True),
        sa.Column('corrective_action', sa.Text(), nullable=False),
        sa.Column('released_by', sa.String(length=64), nullable=True),
        sa.Column('release_note', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('released_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.ForeignKeyConstraint(['triggered_by'], ['users.id']),
        sa.ForeignKeyConstraint(['released_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_quarantine_events_equipment_id', 'equipment_quarantine_events', ['equipment_id'], unique=False)
    op.create_index('ix_equipment_quarantine_events_status', 'equipment_quarantine_events', ['status'], unique=False)

    op.create_table(
        'equipment_instrument_calibrations',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('instrument_id', sa.String(length=64), nullable=False),
        sa.Column('calibrated_at', sa.DateTime(), nullable=False),
        sa.Column('calibration_due_at', sa.DateTime(), nullable=False),
        sa.Column('provider', sa.String(length=200), nullable=False),
        sa.Column('certificate_attachment_id', sa.String(length=64), nullable=True),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('recorded_by', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['instrument_id'], ['equipment_instruments.id']),
        sa.ForeignKeyConstraint(['recorded_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_instrument_calibrations_instrument_id', 'equipment_instrument_calibrations', ['instrument_id'], unique=False)

    op.create_table(
        'equipment_ai_scans',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('equipment_id', sa.String(length=64), nullable=False),
        sa.Column('inspection_id', sa.String(length=64), nullable=True),
        sa.Column('requested_by', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('report_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipment_profiles.id']),
        sa.ForeignKeyConstraint(['inspection_id'], ['equipment_inspections.id']),
        sa.ForeignKeyConstraint(['requested_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_equipment_ai_scans_equipment_id', 'equipment_ai_scans', ['equipment_id'], unique=False)


def downgrade():
    for table in (
        'equipment_ai_scans',
        'equipment_instrument_calibrations',
        'equipment_quarantine_events',
        'equipment_reliability_scores',
        'equipment_safety_alerts',
        'equipment_certificates',
        'equipment_test_results',
        'equipment_maintenance',
        'equipment_attachments',
        'equipment_inspections',
        'equipment_technician_documents',
        'equipment_technicians',
        'equipment_qr_codes',
        'equipment_profiles',
        'equipment_inspection_templates',
        'equipment_instruments',
    ):
        op.drop_table(table)
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.alter_column(
            'role',
            existing_type=sa.Enum('USER', 'ADMIN', 'TECHNICIAN', name='user_role'),
            type_=sa.Enum('USER', 'ADMIN', name='user_role'),
            existing_nullable=False,
        )
