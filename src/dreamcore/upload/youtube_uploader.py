"""YouTube Data API v3 video uploader with resumable upload support."""

import logging
import time
from pathlib import Path

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from dreamcore.upload.metadata import VideoMetadata

logger = logging.getLogger("dreamcore")

# YouTube API upload costs 1600 quota units per video
# Default daily quota is 10,000 units = max 6 uploads/day


class YouTubeUploader:
    """Uploads videos to YouTube using the Data API v3 with resumable uploads."""

    def __init__(self, youtube_service):
        self._service = youtube_service

    def upload(
        self,
        video_path: Path,
        thumbnail_path: Path | None,
        metadata: VideoMetadata,
    ) -> str:
        """Upload a video to YouTube and set its thumbnail.

        Returns the video ID of the uploaded video.
        """
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        file_size_mb = video_path.stat().st_size / (1024 * 1024)
        logger.info("Uploading video: %s (%.1f MB)", video_path.name, file_size_mb)

        body = {
            "snippet": {
                "title": metadata.title,
                "description": metadata.description,
                "tags": metadata.tags,
                "categoryId": metadata.category_id,
                "defaultLanguage": "en",
            },
            "status": {
                "privacyStatus": metadata.privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        # Use resumable upload for large files
        media = MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=10 * 1024 * 1024,  # 10MB chunks
        )

        request = self._service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        # Execute resumable upload with retry on transient failures
        response = None
        retries = 0
        max_retries = 5
        while response is None:
            try:
                status, response = request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    logger.info("Upload progress: %d%%", progress)
                retries = 0  # Reset on success
            except HttpError as e:
                if e.resp.status in (500, 502, 503, 504) and retries < max_retries:
                    retries += 1
                    wait = 2 ** retries
                    logger.warning("Upload error (HTTP %d), retry %d/%d in %ds...",
                                   e.resp.status, retries, max_retries, wait)
                    time.sleep(wait)
                elif e.resp.status == 403 and "quotaExceeded" in str(e):
                    raise RuntimeError("YouTube daily upload quota exceeded. Try again tomorrow.") from e
                else:
                    raise
            except (ConnectionError, TimeoutError) as e:
                if retries < max_retries:
                    retries += 1
                    wait = 2 ** retries
                    logger.warning("Network error, retry %d/%d in %ds: %s",
                                   retries, max_retries, wait, e)
                    time.sleep(wait)
                else:
                    raise RuntimeError(f"Upload failed after {max_retries} retries: {e}") from e

        video_id = response["id"]
        logger.info("Upload complete. Video ID: %s", video_id)

        # Set thumbnail if provided
        if thumbnail_path and thumbnail_path.exists():
            self._set_thumbnail(video_id, thumbnail_path)

        return video_id

    def _set_thumbnail(self, video_id: str, thumbnail_path: Path) -> None:
        """Set the custom thumbnail for an uploaded video."""
        try:
            suffix = thumbnail_path.suffix.lower()
            mimetype = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
            self._service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype=mimetype),
            ).execute()
            logger.info("Thumbnail set for video %s", video_id)
        except Exception as e:
            logger.warning("Failed to set thumbnail for %s: %s", video_id, e)

    def check_quota(self) -> bool:
        """Check if the YouTube API is accessible and quota is available."""
        try:
            self._service.channels().list(part="id", mine=True).execute()
            return True
        except HttpError as e:
            if e.resp.status == 403 and "quotaExceeded" in str(e):
                logger.error("YouTube daily quota exceeded. Try again tomorrow.")
            elif e.resp.status == 401:
                logger.error("YouTube authentication failed. Token may need refresh.")
            else:
                logger.error("YouTube API check failed (HTTP %d): %s", e.resp.status, e)
            return False
        except Exception as e:
            logger.error("YouTube API check failed: %s", e)
            return False
