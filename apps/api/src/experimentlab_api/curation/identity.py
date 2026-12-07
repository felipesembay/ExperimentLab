"""A fixed non-personal identity; never inferred from a client-supplied owner ID."""

from uuid import NAMESPACE_URL, UUID, uuid5


def stable_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, "https://experimentlab.example/curated/v1/" + key)


CURATED_OWNER_ID = stable_id("owner")
CURATED_EMAIL = "curated-demo@experimentlab.example.com"

# Deliberately invalid as an Argon2 hash: no password can authenticate this identity.
CURATED_PASSWORD_DISABLED = "!disabled-curated-workspace-v1!"
