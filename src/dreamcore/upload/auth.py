"""YouTube OAuth2 authentication with token persistence."""

import json
import logging
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger("dreamcore")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def get_youtube_service(
    client_id: str,
    client_secret: str,
    token_path: Path = Path(".youtube_token.json"),
):
    """Get an authenticated YouTube Data API v3 service.

    First run: opens a browser for OAuth consent, saves refresh token.
    Subsequent runs: loads saved token, refreshes if expired.
    """
    credentials = _load_or_create_credentials(client_id, client_secret, token_path)
    service = build("youtube", "v3", credentials=credentials)
    logger.info("YouTube API service authenticated successfully.")
    return service


def _load_or_create_credentials(
    client_id: str, client_secret: str, token_path: Path,
) -> Credentials:
    """Load existing credentials or create new ones via OAuth flow."""
    credentials = None

    # Try loading saved token
    if token_path.exists():
        try:
            credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        except Exception as e:
            logger.warning("Failed to load saved token: %s. Re-authenticating.", e)
            credentials = None

    # Refresh if expired
    if credentials and credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            _save_credentials(credentials, token_path)
            logger.info("YouTube token refreshed.")
            return credentials
        except Exception as e:
            logger.warning("Token refresh failed: %s. Re-authenticating.", e)
            credentials = None

    # Valid credentials exist
    if credentials and credentials.valid:
        return credentials

    # First-time OAuth flow
    logger.info("Starting OAuth2 flow. A browser window will open for authorization.")
    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    credentials = flow.run_local_server(port=8090)
    _save_credentials(credentials, token_path)
    logger.info("YouTube OAuth2 authentication complete. Token saved to %s", token_path)
    return credentials


def _save_credentials(credentials: Credentials, token_path: Path) -> None:
    """Save credentials to a JSON file for reuse."""
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_data = {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": list(credentials.scopes) if credentials.scopes else SCOPES,
    }
    token_path.write_text(json.dumps(token_data, indent=2), encoding="utf-8")
