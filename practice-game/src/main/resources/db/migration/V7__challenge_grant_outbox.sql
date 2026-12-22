CREATE TABLE challenge_grant_outbox (
    result_id BIGINT PRIMARY KEY REFERENCES practice_result(id),
    user_id BIGINT NOT NULL CHECK (user_id > 0),
    submission_id UUID NOT NULL,
    best_updated BOOLEAN NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    amount INTEGER CHECK (amount >= 0),
    completed_at TIMESTAMPTZ,
    blocked_at TIMESTAMPTZ,
    UNIQUE (user_id, submission_id),
    CHECK ((lease_token IS NULL) = (lease_until IS NULL)),
    CHECK ((amount IS NULL) = (completed_at IS NULL)),
    CHECK (completed_at IS NULL OR blocked_at IS NULL)
);

CREATE INDEX challenge_grant_outbox_due
    ON challenge_grant_outbox (next_attempt_at, result_id)
    WHERE completed_at IS NULL AND blocked_at IS NULL;
