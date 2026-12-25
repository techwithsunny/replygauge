-- Give up quickly instead of queueing sign-ins behind a backup or a long transaction.
SET LOCAL lock_timeout = '5s';

-- Better Auth 1.7 refuses to sign in an external account that is linked twice, so the database now
-- prevents it. If a duplicate already exists this fails, before the new images start.
CREATE UNIQUE INDEX "account_provider_account_uidx" ON auth."account" ("providerId", "accountId");

-- Better Auth 1.7 records the signing algorithm and curve next to each key. Existing keys stay null
-- and keep using the configured EdDSA/Ed25519 default.
ALTER TABLE auth.jwks ADD COLUMN IF NOT EXISTS "alg" text;
ALTER TABLE auth.jwks ADD COLUMN IF NOT EXISTS "crv" text;
