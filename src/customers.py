"""Customer and service-address operations for the Neon database.

Uses the existing public.customers and public.customer_addresses tables.
All SQL values are parameterized. This module contains no LiveKit tool wrappers.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from .database import fetch_all, fetch_one, get_db_pool


def _clean_phone(phone: str) -> str:
    value = phone.strip()
    if not value:
        raise ValueError("Phone number is required.")
    return value


async def find_customer(phone: str) -> dict[str, Any] | None:
    """Find one customer by their unique phone number."""
    row = await fetch_one(
        """
        SELECT id, first_name, last_name, phone, email, notes,
               created_at, updated_at
        FROM customers
        WHERE phone = $1
        LIMIT 1
        """,
        _clean_phone(phone),
    )
    return dict(row) if row else None


async def get_customer(customer_id: UUID | str) -> dict[str, Any] | None:
    """Retrieve a customer by database ID."""
    row = await fetch_one(
        """
        SELECT id, first_name, last_name, phone, email, notes,
               created_at, updated_at
        FROM customers
        WHERE id = $1
        """,
        UUID(str(customer_id)),
    )
    return dict(row) if row else None


async def create_customer(
    first_name: str,
    last_name: str,
    phone: str,
    email: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Create a customer, or update supplied details if the phone already exists."""
    first_name = first_name.strip()
    last_name = last_name.strip()
    if not first_name:
        raise ValueError("First name is required.")
    if not last_name:
        raise ValueError("Last name is required.")

    row = await fetch_one(
        """
        INSERT INTO customers (first_name, last_name, phone, email, notes)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (phone) DO UPDATE SET
            first_name = EXCLUDED.first_name,
            last_name = EXCLUDED.last_name,
            email = COALESCE(EXCLUDED.email, customers.email),
            notes = COALESCE(EXCLUDED.notes, customers.notes),
            updated_at = NOW()
        RETURNING id, first_name, last_name, phone, email, notes,
                  created_at, updated_at
        """,
        first_name,
        last_name,
        _clean_phone(phone),
        email.strip() if email and email.strip() else None,
        notes.strip() if notes and notes.strip() else None,
    )
    if row is None:
        raise RuntimeError("Customer could not be created.")
    return dict(row)


async def update_customer(
    customer_id: UUID | str,
    first_name: str | None = None,
    last_name: str | None = None,
    phone: str | None = None,
    email: str | None = None,
    notes: str | None = None,
) -> dict[str, Any] | None:
    """Update provided customer fields; None means leave a field unchanged."""
    row = await fetch_one(
        """
        UPDATE customers
        SET first_name = COALESCE($2, first_name),
            last_name = COALESCE($3, last_name),
            phone = COALESCE($4, phone),
            email = COALESCE($5, email),
            notes = COALESCE($6, notes),
            updated_at = NOW()
        WHERE id = $1
        RETURNING id, first_name, last_name, phone, email, notes,
                  created_at, updated_at
        """,
        UUID(str(customer_id)),
        first_name.strip() if first_name and first_name.strip() else None,
        last_name.strip() if last_name and last_name.strip() else None,
        _clean_phone(phone) if phone else None,
        email.strip() if email and email.strip() else None,
        notes.strip() if notes and notes.strip() else None,
    )
    return dict(row) if row else None


async def get_customer_addresses(
    customer_id: UUID | str,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    """Return a customer's addresses, default address first."""
    rows = await fetch_all(
        """
        SELECT id, customer_id, label, address_line1, address_line2,
               city, state, postal_code, country, is_default, is_active,
               inactive_reason, deactivated_at
        FROM customer_addresses
        WHERE customer_id = $1
          AND ($2::boolean OR is_active = TRUE)
        ORDER BY is_default DESC, is_active DESC, created_at ASC
        """,
        UUID(str(customer_id)),
        include_inactive,
    )
    return [dict(row) for row in rows]


async def add_customer_address(
    customer_id: UUID | str,
    address_line1: str,
    city: str,
    state: str,
    postal_code: str,
    label: str | None = None,
    address_line2: str | None = None,
    country: str = "USA",
    is_default: bool = False,
) -> dict[str, Any]:
    """Add an address and ensure the customer has at most one default address."""
    customer_uuid = UUID(str(customer_id))
    if not address_line1.strip() or not city.strip() or not state.strip():
        raise ValueError("Street address, city, and state are required.")
    if not postal_code.strip():
        raise ValueError("Postal code is required.")

    pool = await get_db_pool()
    async with pool.acquire() as connection:
        async with connection.transaction():
            customer = await connection.fetchval(
                "SELECT id FROM customers WHERE id = $1 FOR UPDATE",
                customer_uuid,
            )
            if customer is None:
                raise ValueError("Customer was not found.")

            has_default = await connection.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1 FROM customer_addresses
                    WHERE customer_id = $1 AND is_active = TRUE AND is_default = TRUE
                )
                """,
                customer_uuid,
            )
            make_default = is_default or not has_default
            if make_default:
                await connection.execute(
                    """
                    UPDATE customer_addresses
                    SET is_default = FALSE
                    WHERE customer_id = $1
                    """,
                    customer_uuid,
                )

            row = await connection.fetchrow(
                """
                INSERT INTO customer_addresses (
                    customer_id, label, address_line1, address_line2,
                    city, state, postal_code, country, is_default, is_active
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, TRUE)
                RETURNING id, customer_id, label, address_line1, address_line2,
                          city, state, postal_code, country, is_default, is_active,
                          inactive_reason, deactivated_at
                """,
                customer_uuid,
                label.strip() if label and label.strip() else None,
                address_line1.strip(),
                address_line2.strip() if address_line2 and address_line2.strip() else None,
                city.strip(),
                state.strip(),
                postal_code.strip(),
                country.strip(),
                make_default,
            )

    if row is None:
        raise RuntimeError("Customer address could not be created.")
    return dict(row)


async def update_customer_address(
    address_id: UUID | str,
    label: str | None = None,
    address_line1: str | None = None,
    address_line2: str | None = None,
    city: str | None = None,
    state: str | None = None,
    postal_code: str | None = None,
    country: str | None = None,
    is_default: bool | None = None,
) -> dict[str, Any] | None:
    """Update supplied address fields and optionally make it the default."""
    address_uuid = UUID(str(address_id))
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        async with connection.transaction():
            current = await connection.fetchrow(
                """
                SELECT id, customer_id FROM customer_addresses
                WHERE id = $1 AND is_active = TRUE
                FOR UPDATE
                """,
                address_uuid,
            )
            if current is None:
                return None

            if is_default:
                await connection.execute(
                    """
                    UPDATE customer_addresses
                    SET is_default = FALSE
                    WHERE customer_id = $1
                    """,
                    current["customer_id"],
                )

            row = await connection.fetchrow(
                """
                UPDATE customer_addresses
                SET label = COALESCE($2, label),
                    address_line1 = COALESCE($3, address_line1),
                    address_line2 = COALESCE($4, address_line2),
                    city = COALESCE($5, city),
                    state = COALESCE($6, state),
                    postal_code = COALESCE($7, postal_code),
                    country = COALESCE($8, country),
                    is_default = COALESCE($9, is_default)
                WHERE id = $1
                RETURNING id, customer_id, label, address_line1, address_line2,
                          city, state, postal_code, country, is_default, is_active,
                          inactive_reason, deactivated_at
                """,
                address_uuid,
                label.strip() if label and label.strip() else None,
                address_line1.strip() if address_line1 and address_line1.strip() else None,
                address_line2.strip() if address_line2 and address_line2.strip() else None,
                city.strip() if city and city.strip() else None,
                state.strip() if state and state.strip() else None,
                postal_code.strip() if postal_code and postal_code.strip() else None,
                country.strip() if country and country.strip() else None,
                is_default,
            )
    return dict(row) if row else None


async def deactivate_customer_address(
    address_id: UUID | str,
    reason: str,
) -> dict[str, Any] | None:
    """Deactivate an address and clear its default status."""
    reason = reason.strip()
    if not reason:
        raise ValueError("A reason is required to deactivate an address.")

    row = await fetch_one(
        """
        UPDATE customer_addresses
        SET is_active = FALSE,
            is_default = FALSE,
            inactive_reason = $2,
            deactivated_at = NOW()
        WHERE id = $1 AND is_active = TRUE
        RETURNING id, customer_id, label, address_line1, address_line2,
                  city, state, postal_code, country, is_default, is_active,
                  inactive_reason, deactivated_at
        """,
        UUID(str(address_id)),
        reason,
    )
    return dict(row) if row else None


async def reactivate_customer_address(
    address_id: UUID | str,
    make_default: bool = False,
) -> dict[str, Any] | None:
    """Reactivate an address, optionally making it the customer's default."""
    address_uuid = UUID(str(address_id))
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        async with connection.transaction():
            current = await connection.fetchrow(
                """
                SELECT id, customer_id FROM customer_addresses
                WHERE id = $1 AND is_active = FALSE
                FOR UPDATE
                """,
                address_uuid,
            )
            if current is None:
                return None

            if make_default:
                await connection.execute(
                    """
                    UPDATE customer_addresses
                    SET is_default = FALSE
                    WHERE customer_id = $1
                    """,
                    current["customer_id"],
                )

            row = await connection.fetchrow(
                """
                UPDATE customer_addresses
                SET is_active = TRUE,
                    is_default = $2,
                    inactive_reason = NULL,
                    deactivated_at = NULL
                WHERE id = $1
                RETURNING id, customer_id, label, address_line1, address_line2,
                          city, state, postal_code, country, is_default, is_active,
                          inactive_reason, deactivated_at
                """,
                address_uuid,
                make_default,
            )
    return dict(row) if row else None


__all__ = [
    "add_customer_address",
    "create_customer",
    "deactivate_customer_address",
    "find_customer",
    "get_customer",
    "get_customer_addresses",
    "reactivate_customer_address",
    "update_customer",
    "update_customer_address",
]
