"""user profiles, phone auth, orders, contributions, trust scores, auth tokens

Revision ID: e5a7c9d1f234
Revises: d2e4f6a8b012
Create Date: 2026-11-15 20:30:00.000000

"""
from typing import Sequence, Union
from alembic import op

revision: str = 'e5a7c9d1f234'
down_revision: Union[str, None] = 'd2e4f6a8b012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _enum(name: str, values: list[str]) -> None:
    vals = ", ".join(f"'{v}'" for v in values)
    op.execute(f"""
        DO $$ BEGIN
            CREATE TYPE {name} AS ENUM ({vals});
        EXCEPTION WHEN duplicate_object THEN null;
        END $$;
    """)


def upgrade() -> None:
    _enum("account_type_enum", ["APP", "SMS_ONLY"])
    _enum("business_type_enum", ["METAL_FABRICATION", "CARPENTRY", "AGRO_PROCESSING", "PACKAGING", "OTHER"])
    _enum("order_status_enum", ["AWAITING_PAYMENT", "PAID", "FULFILLED", "DELIVERED", "CANCELLED"])
    _enum("contribution_payment_status_enum", ["PENDING", "COMPLETED", "FAILED", "CANCELLED"])

    # --- users: profile + phone-based auth ---
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number VARCHAR(20)")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS business_name VARCHAR(255)")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS county VARCHAR(100)")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS account_type account_type_enum NOT NULL DEFAULT 'APP'")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS business_type business_type_enum")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS preferred_supplier_ids UUID[] NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ")
    op.execute("ALTER TABLE users ALTER COLUMN email DROP NOT NULL")
    op.execute("ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_users_county ON users (county)")

    # --- orders ---
    op.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            pool_id       UUID NOT NULL UNIQUE REFERENCES pools(id) ON DELETE CASCADE,
            supplier_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            total_amount  NUMERIC(14, 2) NOT NULL,
            status        order_status_enum NOT NULL DEFAULT 'AWAITING_PAYMENT',
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_orders_pool_id ON orders (pool_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_orders_supplier_id ON orders (supplier_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_orders_status ON orders (status)")

    op.execute("""
        CREATE TABLE IF NOT EXISTS order_contributions (
            id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            order_id               UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            manufacturer_id        UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            rfq_id                 UUID NOT NULL UNIQUE REFERENCES rfqs(id) ON DELETE CASCADE,
            quantity               INTEGER NOT NULL,
            amount_due             NUMERIC(14, 2) NOT NULL,
            payment_status         contribution_payment_status_enum NOT NULL DEFAULT 'PENDING',
            delivery_confirmed     BOOLEAN NOT NULL DEFAULT FALSE,
            delivery_confirmed_at  TIMESTAMPTZ,
            created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at             TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_order_contributions_order_id ON order_contributions (order_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_order_contributions_manufacturer_id ON order_contributions (manufacturer_id)")

    # --- trust scores ---
    op.execute("""
        CREATE TABLE IF NOT EXISTS trust_scores (
            user_id           UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            score             INTEGER,
            fulfilled_orders  INTEGER NOT NULL DEFAULT 0,
            cancelled_orders  INTEGER NOT NULL DEFAULT 0,
            updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # --- auth: refresh-token revocation + password reset OTPs ---
    op.execute("""
        CREATE TABLE IF NOT EXISTS revoked_tokens (
            jti         VARCHAR(64) PRIMARY KEY,
            user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at  TIMESTAMPTZ NOT NULL,
            revoked_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_revoked_tokens_user_id ON revoked_tokens (user_id)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_otps (
            user_id     UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            otp_hash    VARCHAR NOT NULL,
            attempts    INTEGER NOT NULL DEFAULT 0,
            expires_at  TIMESTAMPTZ NOT NULL,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS password_reset_otps")
    op.execute("DROP TABLE IF EXISTS revoked_tokens")
    op.execute("DROP TABLE IF EXISTS trust_scores")
    op.execute("DROP TABLE IF EXISTS order_contributions")
    op.execute("DROP TABLE IF EXISTS orders")
    op.execute("DROP INDEX IF EXISTS ix_users_county")
    op.execute("DROP INDEX IF EXISTS ix_users_phone_number")
    for col in ("locked_until", "failed_login_attempts", "preferred_supplier_ids", "business_type",
                "account_type", "county", "business_name", "phone_number"):
        op.execute(f"ALTER TABLE users DROP COLUMN IF EXISTS {col}")
    op.execute("DROP TYPE IF EXISTS contribution_payment_status_enum")
    op.execute("DROP TYPE IF EXISTS order_status_enum")
    op.execute("DROP TYPE IF EXISTS business_type_enum")
    op.execute("DROP TYPE IF EXISTS account_type_enum")
