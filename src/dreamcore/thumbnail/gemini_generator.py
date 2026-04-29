"""Thumbnail generator using Google Gemini (Nano Banana) image generation API."""

import logging
import time
from pathlib import Path
from uuid import uuid4

from google import genai
from google.genai import types

from dreamcore.interfaces.thumbnail_generator import GeneratedThumbnail

logger = logging.getLogger("dreamcore")

# Aspect ratio mapping for YouTube thumbnails
YOUTUBE_THUMBNAIL_RATIO = "16:9"


class GeminiThumbnailGenerator:
    """Generates dreamcore-style thumbnails using Gemini's image generation API.

    Uses the free tier of Gemini API (Nano Banana / Nano Banana 2).
    """

    def __init__(self, api_key: str, output_dir: Path,
                 model: str = "gemini-3.1-flash-image-preview"):
        self._client = genai.Client(api_key=api_key)
        self._output_dir = output_dir
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._model = model

    def generate(
        self,
        prompt: str,
        resolution: tuple[int, int] = (1280, 720),
    ) -> GeneratedThumbnail:
        """Generate a thumbnail image from a text prompt."""
        logger.info("Generating thumbnail with Gemini: %s...", prompt[:80])

        # Retry with backoff for rate limiting
        last_error = None
        for attempt in range(3):
            if attempt > 0:
                wait = 2 ** attempt * 10  # 20s, 40s
                logger.warning("Gemini rate limited, retry %d/3 in %ds...", attempt + 1, wait)
                time.sleep(wait)
            try:
                return self._call_api(prompt, resolution)
            except Exception as e:
                last_error = e
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    continue  # Rate limited, retry
                raise  # Other error, don't retry

        raise RuntimeError(f"Gemini API failed after 3 retries: {last_error}") from last_error

    def _call_api(self, prompt: str, resolution: tuple[int, int]) -> GeneratedThumbnail:
        """Internal API call."""
        response = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio=YOUTUBE_THUMBNAIL_RATIO,
                ),
            ),
        )

        # Extract and save image
        if not response.parts:
            raise RuntimeError("Gemini returned empty response. Try a different prompt.")

        for part in response.parts:
            if part.inline_data is not None:
                image = part.as_image()
                file_name = f"thumbnail_{uuid4().hex[:8]}.png"
                file_path = self._output_dir / file_name
                image.save(str(file_path))

                if not file_path.exists() or file_path.stat().st_size < 100:
                    raise RuntimeError(f"Thumbnail file save failed or empty: {file_path}")

                logger.info("Thumbnail saved: %s (%d bytes)", file_path, file_path.stat().st_size)
                return GeneratedThumbnail(
                    file_path=file_path,
                    resolution=resolution,
                )
            elif part.text is not None:
                logger.warning("Gemini returned text instead of image: %s", part.text[:200])

        raise RuntimeError("Gemini did not return image data. Response contained text or other format.")

    def health_check(self) -> bool:
        """Check if the Gemini API key is valid."""
        try:
            # Simple test: list models
            self._client.models.list()
            logger.info("Gemini API key is valid.")
            return True
        except Exception as e:
            logger.error("Gemini API health check failed: %s", e)
            return False
