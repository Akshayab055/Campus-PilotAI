"""Generate independent secrets for the local backend environment."""
from secrets import token_urlsafe

from cryptography.fernet import Fernet


if __name__ == "__main__":
    print("SESSION_SECRET=" + token_urlsafe(48))
    print("TOKEN_ENCRYPTION_KEY=" + Fernet.generate_key().decode())
    print("COORDINATOR_PASSWORD=" + token_urlsafe(24))
