"""One-time YouTube OAuth2 setup and test.

Usage:
  python scripts/test_youtube_auth.py

This script:
  1. Initiates the OAuth2 flow (opens browser for consent)
  2. Saves the refresh token for future use
  3. Tests the connection by listing your channel info
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dreamcore.config import load_config
from dreamcore.upload.auth import get_youtube_service
from dreamcore.utils.logger import setup_logger


def main():
    setup_logger(level="INFO")
    config = load_config()

    print("\n=== YouTube OAuth2 Setup ===\n")
    print("A browser window will open for Google authorization.")
    print("Sign in and allow access to your YouTube account.\n")

    try:
        service = get_youtube_service(
            client_id=config.google_client_id,
            client_secret=config.google_client_secret,
        )

        # Test: get channel info
        response = service.channels().list(part="snippet", mine=True).execute()
        channels = response.get("items", [])

        if channels:
            channel = channels[0]
            print(f"\nAuthentication SUCCESS!")
            print(f"Channel: {channel['snippet']['title']}")
            print(f"Channel ID: {channel['id']}")
            print(f"\nToken saved to .youtube_token.json")
            print("You won't need to re-authenticate unless the token is revoked.")
        else:
            print("\nAuthentication succeeded but no channel found.")
            print("Make sure you have a YouTube channel on this account.")

    except Exception as e:
        print(f"\nAuthentication FAILED: {e}")
        print("\nTroubleshooting:")
        print("  1. Check GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env")
        print("  2. Ensure YouTube Data API v3 is enabled in Google Cloud Console")
        print("  3. Add http://localhost:8090 to authorized redirect URIs")
        sys.exit(1)


if __name__ == "__main__":
    main()
