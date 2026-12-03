-- Discord snowflakes are stored as BIGINT: Postgres has no UNSIGNED type, but every
-- snowflake fits comfortably within signed 64-bit range, so plain BIGINT is fine.

CREATE TABLE IF NOT EXISTS moderations (
    id          SERIAL PRIMARY KEY,
    guild_id    BIGINT NOT NULL,
    user_id     BIGINT NOT NULL,
    action      VARCHAR(10) NOT NULL,
    created     BIGINT NOT NULL,
    value       INT NOT NULL DEFAULT 0,
    expire_time BIGINT NULL DEFAULT NULL,
    reason      TEXT,
    comment     TEXT NULL DEFAULT NULL,
    moderator   BIGINT NULL DEFAULT NULL,
    active      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS moderations_action_active_expire_time
    ON moderations (action, active, expire_time);
CREATE INDEX IF NOT EXISTS moderations_guild_user_action_active
    ON moderations (guild_id, user_id, action, active);
CREATE INDEX IF NOT EXISTS moderations_moderator_guild_action
    ON moderations (moderator, guild_id, action);
CREATE INDEX IF NOT EXISTS moderations_guild_created
    ON moderations (guild_id, created);

CREATE TABLE IF NOT EXISTS confirmations (
    id      SERIAL PRIMARY KEY,
    data    TEXT NOT NULL,
    expires BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS confirmations_expires ON confirmations (expires);

CREATE TABLE IF NOT EXISTS guild_settings (
    guild_id BIGINT PRIMARY KEY,
    data     JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS bad_words (
    id                   SERIAL PRIMARY KEY,
    guild_id             BIGINT NOT NULL,
    trigger_type         VARCHAR(10) NOT NULL,
    trigger_content      TEXT NOT NULL,
    trigger_flags        TEXT NULL DEFAULT NULL,
    punishment_action    VARCHAR(10) NOT NULL DEFAULT 'none',
    punishment_duration  BIGINT NULL DEFAULT NULL,
    punishment_count     INT NULL DEFAULT NULL,
    response             TEXT NOT NULL DEFAULT 'disabled',
    dm                   TEXT NULL DEFAULT NULL,
    is_global            BOOLEAN NOT NULL DEFAULT FALSE,
    channel_ids          BIGINT[] NOT NULL DEFAULT '{}',
    priority             INT NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS bad_words_guild_id ON bad_words (guild_id);
CREATE INDEX IF NOT EXISTS bad_words_channel_ids ON bad_words USING GIN (channel_ids);

CREATE TABLE IF NOT EXISTS auto_responses (
    id               SERIAL PRIMARY KEY,
    guild_id         BIGINT NOT NULL,
    trigger_type     VARCHAR(10) NOT NULL,
    trigger_content  TEXT NOT NULL,
    trigger_flags    TEXT NULL DEFAULT NULL,
    response         TEXT NOT NULL,
    is_global        BOOLEAN NOT NULL DEFAULT FALSE,
    channel_ids      BIGINT[] NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS auto_responses_guild_id ON auto_responses (guild_id);
CREATE INDEX IF NOT EXISTS auto_responses_channel_ids ON auto_responses USING GIN (channel_ids);

CREATE TABLE IF NOT EXISTS channel_settings (
    channel_id BIGINT PRIMARY KEY,
    guild_id   BIGINT NOT NULL,
    data       JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS channel_settings_guild_id ON channel_settings (guild_id);

CREATE TABLE IF NOT EXISTS balances (
    guild_id BIGINT NOT NULL,
    user_id  BIGINT NOT NULL,
    amount   BIGINT NOT NULL DEFAULT 0 CHECK (amount >= 0),
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS gifs (
    id     SERIAL PRIMARY KEY,
    action VARCHAR(20) NOT NULL,
    url    TEXT NOT NULL,
    UNIQUE (action, url)
);

CREATE TABLE IF NOT EXISTS blacklist (
    kind      VARCHAR(10) NOT NULL,
    target_id BIGINT NOT NULL,
    reason    TEXT NULL DEFAULT NULL,
    created   BIGINT NOT NULL,
    PRIMARY KEY (kind, target_id)
);
ALTER TABLE blacklist ADD COLUMN IF NOT EXISTS name TEXT NULL DEFAULT NULL;

CREATE TABLE IF NOT EXISTS suggestions (
    id              SERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL,
    guild_id        BIGINT NULL DEFAULT NULL,
    content         TEXT NOT NULL,
    status          VARCHAR(10) NOT NULL DEFAULT 'pending',
    channel_id      BIGINT NULL DEFAULT NULL,
    message_id      BIGINT NULL DEFAULT NULL,
    decided_by      BIGINT NULL DEFAULT NULL,
    decision_reason TEXT NULL DEFAULT NULL,
    created         BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_claims (
    guild_id   BIGINT NOT NULL,
    user_id    BIGINT NOT NULL,
    last_claim DATE NOT NULL,
    streak     INT NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS shop_items (
    id          SERIAL PRIMARY KEY,
    guild_id    BIGINT NOT NULL,
    name        TEXT NOT NULL,
    price       BIGINT NOT NULL CHECK (price > 0),
    role_id     BIGINT NULL DEFAULT NULL,
    description TEXT NULL DEFAULT NULL,
    active      BOOLEAN NOT NULL DEFAULT TRUE
);

-- Removed items stay for inventories, so only active names need to be unique.
CREATE UNIQUE INDEX IF NOT EXISTS shop_items_active_name
    ON shop_items (guild_id, lower(name)) WHERE active;

CREATE TABLE IF NOT EXISTS purchases (
    id       SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    user_id  BIGINT NOT NULL,
    item_id  INT NOT NULL REFERENCES shop_items (id),
    price    BIGINT NOT NULL,
    created  BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS purchases_guild_user ON purchases (guild_id, user_id);

CREATE TABLE IF NOT EXISTS action_counts (
    from_id BIGINT NOT NULL,
    to_id   BIGINT NOT NULL,
    action  VARCHAR(20) NOT NULL,
    count   INT NOT NULL,
    PRIMARY KEY (from_id, to_id, action)
);

CREATE INDEX IF NOT EXISTS action_counts_to_id ON action_counts (to_id);

-- max_level is the highest level ever reached, so cashing XP in and leveling back up
-- doesn't pay out or grant rewards a second time.
CREATE TABLE IF NOT EXISTS levels (
    guild_id   BIGINT NOT NULL,
    user_id    BIGINT NOT NULL,
    xp         BIGINT NOT NULL CHECK (xp >= 0),
    max_level  INT NOT NULL DEFAULT 0,
    last_award BIGINT NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS level_rewards (
    guild_id BIGINT NOT NULL,
    level    INT NOT NULL,
    role_id  BIGINT NOT NULL,
    PRIMARY KEY (guild_id, level)
);

-- Bets taken for games that wait on buttons (blackjack, rps). Anything still here on
-- startup belonged to a game the restart killed, so it's refunded.
CREATE TABLE IF NOT EXISTS held_bets (
    id       SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    user_id  BIGINT NOT NULL,
    amount   BIGINT NOT NULL CHECK (amount > 0),
    game     VARCHAR(20) NOT NULL,
    created  BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS rob_cooldowns (
    guild_id     BIGINT NOT NULL,
    user_id      BIGINT NOT NULL,
    last_attempt BIGINT NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS reminders (
    id         SERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL,
    channel_id BIGINT NULL DEFAULT NULL,
    due        BIGINT NOT NULL,
    text       TEXT NOT NULL,
    created    BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS reminders_due ON reminders (due);
CREATE INDEX IF NOT EXISTS reminders_user_id ON reminders (user_id);

-- Dashboard logins. Only a hash of the cookie's token is stored.
CREATE TABLE IF NOT EXISTS dashboard_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    BIGINT NOT NULL,
    username   TEXT NOT NULL,
    avatar     TEXT NULL,
    expires_at BIGINT NOT NULL
);
