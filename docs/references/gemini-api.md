# Gemini API Reference

## 이미지 생성 (Nano Banana)

- **모델**: `gemini-3.1-flash-image-preview` (Nano Banana 2)
- **무료 한도**: 일 500회
- **해상도**: 512, 1K, 2K, 4K
- **비율**: 1:1, 16:9, 9:16 등

## 코드 예시

```python
from google import genai
from google.genai import types

client = genai.Client(api_key="YOUR_KEY")
response = client.models.generate_content(
    model="gemini-3.1-flash-image-preview",
    contents="dreamcore liminal space, empty hallway",
    config=types.GenerateContentConfig(
        response_modalities=["IMAGE"],
        image_config=types.ImageConfig(aspect_ratio="16:9"),
    ),
)
for part in response.parts:
    if part.inline_data:
        part.as_image().save("thumbnail.png")
```

## 필요 패키지

```
pip install google-genai Pillow
```
