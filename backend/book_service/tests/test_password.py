"""Unit tests for password hashing module."""

from book_service.auth.password import hash_password, verify_password


def test_hash_password_returns_bcrypt_hash():
    """Hashed password should be a bcrypt-formatted string."""
    hashed = hash_password("mysecret")
    assert hashed.startswith("$2b$")


def test_verify_password_correct():
    """verify_password returns True for matching password."""
    hashed = hash_password("correctpassword")
    assert verify_password("correctpassword", hashed) is True


def test_verify_password_incorrect():
    """verify_password returns False for non-matching password."""
    hashed = hash_password("correctpassword")
    assert verify_password("wrongpassword", hashed) is False


def test_hash_password_produces_different_hashes():
    """Same password hashed twice should produce different hashes (due to salt)."""
    h1 = hash_password("samepassword")
    h2 = hash_password("samepassword")
    assert h1 != h2


def test_verify_password_works_with_different_hashes_of_same_password():
    """Both hashes of the same password should verify correctly."""
    h1 = hash_password("samepassword")
    h2 = hash_password("samepassword")
    assert verify_password("samepassword", h1) is True
    assert verify_password("samepassword", h2) is True
