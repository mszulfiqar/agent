-- Apex Heating & Air — initial Neon schema
-- Run this once in the Neon SQL Editor for the intended project/branch.
-- Safe to run again: existing tables and indexes are not dropped.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'appointment_status') THEN
        CREATE TYPE appointment_status AS ENUM (
            'pending_approval',
            'pending_calendar',
            'confirmed',
            'rejected',
            'cancelled',
            'completed'
        );
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'calendar_booking_status') THEN
        CREATE TYPE calendar_booking_status AS ENUM (
            'not_started',
            'pending',
            'booked',
            'failed',
            'cancelled'
        );
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    email TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT customers_first_name_not_blank CHECK (length(trim(first_name)) > 0),
    CONSTRAINT customers_last_name_not_blank CHECK (length(trim(last_name)) > 0),
    CONSTRAINT customers_phone_not_blank CHECK (length(trim(phone)) > 0)
);

CREATE TABLE IF NOT EXISTS public.customer_addresses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES public.customers(id) ON DELETE CASCADE,
    label TEXT,
    address_line1 TEXT NOT NULL,
    address_line2 TEXT,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    postal_code TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'USA',
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    inactive_reason TEXT,
    deactivated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT customer_addresses_required_fields CHECK (
        length(trim(address_line1)) > 0
        AND length(trim(city)) > 0
        AND length(trim(state)) > 0
        AND length(trim(postal_code)) > 0
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS customer_addresses_one_active_default
    ON public.customer_addresses (customer_id)
    WHERE is_active = TRUE AND is_default = TRUE;

CREATE INDEX IF NOT EXISTS customer_addresses_customer_idx
    ON public.customer_addresses (customer_id);

CREATE TABLE IF NOT EXISTS public.technicians (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    google_calendar_id TEXT NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT technicians_name_not_blank CHECK (
        length(trim(first_name)) > 0 AND length(trim(last_name)) > 0
    ),
    CONSTRAINT technicians_calendar_not_blank CHECK (length(trim(google_calendar_id)) > 0)
);

CREATE TABLE IF NOT EXISTS public.call_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    caller_phone TEXT,
    livekit_room_name TEXT,
    call_direction TEXT NOT NULL DEFAULT 'inbound',
    call_status TEXT NOT NULL DEFAULT 'completed',
    summary TEXT,
    outcome TEXT,
    human_handoff_requested BOOLEAN NOT NULL DEFAULT FALSE,
    handoff_reason TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT call_logs_direction_valid CHECK (call_direction IN ('inbound', 'outbound')),
    CONSTRAINT call_logs_time_valid CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE IF NOT EXISTS public.appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES public.customers(id) ON DELETE RESTRICT,
    customer_address_id UUID NOT NULL REFERENCES public.customer_addresses(id) ON DELETE RESTRICT,
    assigned_technician_id UUID NOT NULL REFERENCES public.technicians(id) ON DELETE RESTRICT,
    call_id UUID REFERENCES public.call_logs(id) ON DELETE SET NULL,
    requested_start TIMESTAMPTZ NOT NULL,
    requested_end TIMESTAMPTZ NOT NULL,
    scheduled_start TIMESTAMPTZ NOT NULL,
    scheduled_end TIMESTAMPTZ NOT NULL,
    appointment_type TEXT NOT NULL,
    status appointment_status NOT NULL DEFAULT 'pending_calendar',
    calendar_status calendar_booking_status NOT NULL DEFAULT 'not_started',
    google_calendar_event_id TEXT,
    service_details TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT appointments_type_valid CHECK (
        appointment_type IN ('repair', 'maintenance_tune_up', 'new_system_estimate')
    ),
    CONSTRAINT appointments_time_valid CHECK (
        requested_end > requested_start AND scheduled_end > scheduled_start
    ),
    CONSTRAINT appointments_two_hour_window CHECK (
        scheduled_end - scheduled_start = INTERVAL '2 hours'
    ),
    CONSTRAINT appointments_calendar_event_unique UNIQUE (google_calendar_event_id)
);

CREATE INDEX IF NOT EXISTS appointments_technician_schedule_idx
    ON public.appointments (assigned_technician_id, scheduled_start, scheduled_end);

CREATE INDEX IF NOT EXISTS appointments_customer_idx
    ON public.appointments (customer_id, created_at DESC);

CREATE INDEX IF NOT EXISTS appointments_status_idx
    ON public.appointments (status, calendar_status);

CREATE INDEX IF NOT EXISTS call_logs_customer_idx
    ON public.call_logs (customer_id, started_at DESC);

-- Keep updated_at current when customer, technician, or appointment rows change.
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS customers_set_updated_at ON public.customers;
CREATE TRIGGER customers_set_updated_at
    BEFORE UPDATE ON public.customers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS technicians_set_updated_at ON public.technicians;
CREATE TRIGGER technicians_set_updated_at
    BEFORE UPDATE ON public.technicians
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS appointments_set_updated_at ON public.appointments;
CREATE TRIGGER appointments_set_updated_at
    BEFORE UPDATE ON public.appointments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
