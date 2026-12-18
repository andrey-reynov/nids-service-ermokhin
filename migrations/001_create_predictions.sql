CREATE TABLE IF NOT EXISTS predictions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    model_version TEXT NOT NULL,
    protocol_type TEXT NOT NULL,
    service TEXT NOT NULL,
    flag TEXT NOT NULL,
    duration DOUBLE PRECISION NOT NULL CHECK (duration >= 0),
    features JSONB NOT NULL,
    prediction TEXT NOT NULL CHECK (prediction IN ('attack', 'normal')),
    probability DOUBLE PRECISION NOT NULL CHECK (probability BETWEEN 0 AND 1),
    response_ms DOUBLE PRECISION NOT NULL CHECK (response_ms >= 0)
);
