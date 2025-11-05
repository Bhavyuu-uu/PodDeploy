"""Tests for GitHub webhook handling."""
import hashlib
import hmac

import pytest

from poddeploy.github.webhook import verify_github_signature, GitHubSignatureError


class TestWebhookSignature:
    """Test webhook signature verification."""

    def test_verify_valid_signature(self):
        """Test verifying valid signature."""
        secret = "test-secret"
        payload = b'{"test": "data"}'
        signature = "sha256=" + hmac.new(
            secret.encode(), payload, hashlib.sha256
        ).hexdigest()

        assert verify_github_signature(payload, signature, secret) is True

    def test_verify_invalid_signature(self):
        """Test verifying invalid signature."""
        secret = "test-secret"
        payload = b'{"test": "data"}'
        signature = "sha256=invalid"

        with pytest.raises(GitHubSignatureError):
            verify_github_signature(payload, signature, secret)

    def test_verify_missing_signature(self):
        """Test verifying with missing signature."""
        with pytest.raises(GitHubSignatureError):
            verify_github_signature(b"data", "", "secret")

    def test_verify_wrong_format(self):
        """Test verifying with wrong format."""
        with pytest.raises(GitHubSignatureError):
            verify_github_signature(b"data", "wrongformat", "secret")
