"""
Security hardening and protection utilities

Implements input sanitization, CSRF protection, rate limiting, and security headers.
"""

import logging
import hashlib
import re
import time
from typing import Optional, Callable
from urllib.parse import urljoin, urlparse
from functools import wraps
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import Request, HTTPException, status

logger = logging.getLogger(__name__)


class InputSanitizer:
    """Sanitize and validate user inputs."""
    
    # Regular expression patterns for validation
    PATTERNS = {
        "url": re.compile(
            r"^https?://[a-zA-Z0-9\-._~:/?#\[\]@!$&'()*+,;=]+$"
        ),
        "email": re.compile(
            r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        ),
        "alphanum": re.compile(r"^[a-zA-Z0-9_-]+$"),
        "sql_inject": re.compile(
            r"(\bOR\b|\bAND\b|\bUNION\b|\bSELECT\b|\bINSERT\b|\bDROP\b|\bDELETE\b)",
            re.IGNORECASE
        ),
        "xss": re.compile(r"(<|>|\"|\')"),
    }
    
    @staticmethod
    def sanitize_string(value: str, max_length: int = 500) -> str:
        """
        Sanitize string input.
        
        - Strips whitespace
        - Enforces max length
        - Removes control characters
        """
        if not isinstance(value, str):
            raise ValueError("Input must be a string")
        
        # Strip whitespace
        value = value.strip()
        
        # Enforce max length
        if len(value) > max_length:
            raise ValueError(f"Input exceeds maximum length of {max_length}")
        
        # Remove control characters
        value = "".join(char for char in value if ord(char) >= 32 or char == "\n")
        
        return value
    
    @staticmethod
    def validate_url(url: str) -> str:
        """
        Validate and sanitize URL.
        
        Ensures URL is properly formatted and from expected origin.
        """
        try:
            if not InputSanitizer.PATTERNS["url"].match(url):
                raise ValueError("Invalid URL format")
            
            # Parse URL to ensure it's valid
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("URL must include scheme and netloc")
            
            return url
        
        except Exception as e:
            logger.warning("URL validation failed: %s", str(e))
            raise ValueError(f"Invalid URL: {str(e)}")
    
    @staticmethod
    def validate_email(email: str) -> str:
        """Validate email address."""
        if not InputSanitizer.PATTERNS["email"].match(email):
            raise ValueError("Invalid email address")
        return email.lower()
    
    @staticmethod
    def check_sql_injection(value: str) -> bool:
        """
        Check for potential SQL injection patterns.
        
        Returns True if suspicious patterns detected.
        """
        if InputSanitizer.PATTERNS["sql_inject"].search(value):
            logger.warning("Potential SQL injection detected: %s", value[:50])
            return True
        return False
    
    @staticmethod
    def check_xss(value: str) -> bool:
        """
        Check for potential XSS attack patterns.
        
        Returns True if suspicious patterns detected.
        """
        # Simple XSS check - would be more sophisticated in production
        xss_keywords = [
            "<script", "javascript:", "onerror=", "onclick=", "onload=",
            "<iframe", "<img", "<embed", "<object"
        ]
        
        value_lower = value.lower()
        for keyword in xss_keywords:
            if keyword in value_lower:
                logger.warning("Potential XSS detected: %s", value[:50])
                return True
        return False
    
    @staticmethod
    def escape_html(value: str) -> str:
        """Escape HTML special characters."""
        return (
            value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )


class RateLimiter:
    """Token bucket rate limiter."""
    
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum requests per window
            window_seconds: Time window in seconds
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
    
    def is_allowed(self, identifier: str) -> bool:
        """
        Check if request is allowed under rate limit.
        
        Args:
            identifier: Unique identifier (IP, user ID, API key, etc.)
        
        Returns:
            True if request is allowed, False if rate limited
        """
        now = time.time()
        window_start = now - self.window_seconds
        
        # Clean old requests outside window
        self.requests[identifier] = [
            req_time for req_time in self.requests[identifier]
            if req_time > window_start
        ]
        
        # Check if at limit
        if len(self.requests[identifier]) >= self.max_requests:
            logger.warning(f"Rate limit exceeded for {identifier}")
            return False
        
        # Add current request
        self.requests[identifier].append(now)
        return True
    
    def get_retry_after(self, identifier: str) -> int:
        """Get seconds to wait before retry."""
        if not self.requests[identifier]:
            return 0
        
        oldest_request = min(self.requests[identifier])
        retry_after = int((oldest_request + self.window_seconds - time.time()) + 1)
        return max(1, retry_after)


class CSRFProtector:
    """CSRF token generation and verification."""
    
    @staticmethod
    def generate_token(session_id: str, client_ip: str) -> str:
        """
        Generate CSRF token.
        
        Args:
            session_id: Unique session identifier
            client_ip: Client IP address
        
        Returns:
            CSRF token
        """
        seed = f"{session_id}:{client_ip}:{time.time()}"
        token = hashlib.sha256(seed.encode()).hexdigest()
        return token
    
    @staticmethod
    def verify_token(
        token: str,
        session_id: str,
        client_ip: str,
        max_age_seconds: int = 3600
    ) -> bool:
        """
        Verify CSRF token.
        
        Note: In production, would store tokens with creation time.
        This is simplified version.
        """
        if not token:
            return False
        
        # Verify token format
        if len(token) != 64:
            return False
        
        # Attempt to match pattern (simplified)
        expected = CSRFProtector.generate_token(session_id, client_ip)
        
        # Use timing-safe comparison to prevent timing attacks
        return CSRFProtector._constant_time_compare(token, expected)
    
    @staticmethod
    def _constant_time_compare(a: str, b: str) -> bool:
        """Constant-time string comparison to prevent timing attacks."""
        if len(a) != len(b):
            return False
        
        result = 0
        for x, y in zip(a, b):
            result |= ord(x) ^ ord(y)
        
        return result == 0


class SecurityHeaders:
    """Generate security headers."""
    
    @staticmethod
    def get_security_headers() -> dict:
        """Get recommended security headers."""
        return {
            # Prevent clickjacking
            "X-Frame-Options": "DENY",
            # Prevent MIME type sniffing
            "X-Content-Type-Options": "nosniff",
            # Enable XSS protection
            "X-XSS-Protection": "1; mode=block",
            # Content Security Policy
            "Content-Security-Policy": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "frame-ancestors 'none'"
            ),
            # Referrer Policy
            "Referrer-Policy": "strict-origin-when-cross-origin",
            # Permissions Policy
            "Permissions-Policy": (
                "geolocation=(), "
                "microphone=(), "
                "camera=(), "
                "payment=()"
            ),
            # Enforce HTTPS
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        }


async def rate_limit_middleware(
    request: Request,
    identifier: str,
    limiter: RateLimiter
) -> Optional[HTTPException]:
    """
    Rate limiting middleware.
    
    Returns exception if rate limited, None otherwise.
    """
    if not limiter.is_allowed(identifier):
        retry_after = limiter.get_retry_after(identifier)
        
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)}
        )
    
    return None


def validate_request_body(max_size_bytes: int = 10_000_000):
    """Decorator to validate request body size."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            content_length = request.headers.get("content-length")
            
            if content_length:
                if int(content_length) > max_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Request body exceeds maximum size of {max_size_bytes} bytes"
                    )
            
            return await func(request, *args, **kwargs)
        
        return wrapper
    
    return decorator


# Global rate limiters
GENERAL_LIMITER = RateLimiter(max_requests=100, window_seconds=60)
API_LIMITER = RateLimiter(max_requests=1000, window_seconds=60)
AUTH_LIMITER = RateLimiter(max_requests=10, window_seconds=300)  # Stricter for auth


def get_client_identifier(request: Request) -> str:
    """Get unique client identifier from request."""
    # Try X-Forwarded-For header first (behind proxy)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    
    # Fall back to remote address
    return request.client.host if request.client else "unknown"
