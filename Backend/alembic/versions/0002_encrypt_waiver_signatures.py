"""encrypt waiver signature payloads

Waiver answers, typed names, signature values and amendment history move from four
plaintext columns into one AES-GCM-encrypted document per signature. Each row gets its
own random 256-bit data key, wrapped with the deployment's WAIVER_MASTER_KEY and stored
in the same row.

The upgrade reads every existing signature, encrypts it, then drops the old plaintext
columns. Both the encryption and the drop run in the migration's transaction, so a
failure leaves the old data intact. The key must be present in the migration process's
environment; the deployment's migrate service receives it from `.env`.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-27 00:00:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from core import waiver_crypto

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _rows(bind, columns: str):
    return bind.execute(
        sa.text(f"SELECT {columns} FROM waiver_signatures ORDER BY id")
    ).mappings().all()


def upgrade() -> None:
    """Encrypt every existing signature, then remove the plaintext columns."""
    # Fail before changing the schema if the deployment has no usable master key. This
    # also catches a malformed key while the transaction can still be rolled back.
    waiver_crypto.require_master_key()

    op.add_column(
        "waiver_signatures",
        sa.Column("wrapped_data_key", sa.LargeBinary(), nullable=True),
    )
    op.add_column(
        "waiver_signatures",
        sa.Column("encrypted_payload", sa.LargeBinary(), nullable=True),
    )

    bind = op.get_bind()
    rows = _rows(
        bind,
        "id, form_id, account_id, answers, signature_name, signatures, amendments",
    )
    for row in rows:
        secrets_value = waiver_crypto.make_secrets(
            answers=row["answers"] or {},
            signature_name=str(row["signature_name"] or ""),
            signatures=row["signatures"] or [],
            amendments=row["amendments"] or [],
        )
        wrapped, encrypted = waiver_crypto.encrypt_new(
            secrets_value,
            form_id=row["form_id"],
            account_id=row["account_id"],
        )
        bind.execute(
            sa.text(
                "UPDATE waiver_signatures "
                "SET wrapped_data_key = :wrapped, encrypted_payload = :encrypted "
                "WHERE id = :id"
            ),
            {"wrapped": wrapped, "encrypted": encrypted, "id": row["id"]},
        )

    op.alter_column("waiver_signatures", "wrapped_data_key", nullable=False)
    op.alter_column("waiver_signatures", "encrypted_payload", nullable=False)

    op.drop_column("waiver_signatures", "answers")
    op.drop_column("waiver_signatures", "signature_name")
    op.drop_column("waiver_signatures", "signatures")
    op.drop_column("waiver_signatures", "amendments")


def downgrade() -> None:
    """Restore the plaintext columns by decrypting every signature payload.

    This intentionally needs the same master key that encrypted the rows. A downgrade
    cannot restore data whose key is gone.
    """
    waiver_crypto.require_master_key()

    op.add_column(
        "waiver_signatures",
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "waiver_signatures",
        sa.Column("signature_name", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "waiver_signatures",
        sa.Column("signatures", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "waiver_signatures",
        sa.Column("amendments", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    bind = op.get_bind()
    rows = _rows(
        bind, "id, form_id, account_id, wrapped_data_key, encrypted_payload"
    )
    for row in rows:
        secrets_value = waiver_crypto.decrypt(
            row["wrapped_data_key"],
            row["encrypted_payload"],
            form_id=row["form_id"],
            account_id=row["account_id"],
        )
        bind.execute(
            sa.text(
                "UPDATE waiver_signatures SET "
                "answers = CAST(:answers AS jsonb), "
                "signature_name = :signature_name, "
                "signatures = CAST(:signatures AS jsonb), "
                "amendments = CAST(:amendments AS jsonb) "
                "WHERE id = :id"
            ),
            {
                "answers": json.dumps(secrets_value.answers, ensure_ascii=False),
                "signature_name": secrets_value.signature_name,
                "signatures": json.dumps(secrets_value.signatures, ensure_ascii=False),
                "amendments": json.dumps(secrets_value.amendments, ensure_ascii=False),
                "id": row["id"],
            },
        )

    op.alter_column("waiver_signatures", "answers", nullable=False)
    op.alter_column("waiver_signatures", "signature_name", nullable=False)
    op.alter_column("waiver_signatures", "signatures", nullable=False)
    op.alter_column("waiver_signatures", "amendments", nullable=False)

    op.drop_column("waiver_signatures", "wrapped_data_key")
    op.drop_column("waiver_signatures", "encrypted_payload")
