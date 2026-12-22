CREATE TABLE challenge_grant_receipt (
    user_id BIGINT NOT NULL CHECK (user_id > 0),
    submission_id UUID NOT NULL,
    result_id BIGINT NOT NULL CHECK (result_id > 0),
    reached_round INTEGER NOT NULL CHECK (reached_round BETWEEN 1 AND 10000),
    amount INTEGER NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, submission_id)
);
