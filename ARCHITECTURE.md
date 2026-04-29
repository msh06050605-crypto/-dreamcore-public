# ARCHITECTURE

## Overview

DREAMCORE는 Python 기반 YouTube 자동화 파이프라인으로, dreamcore/backrooms 스타일 앰비��트 음악 플레이리스트를 생성하고 업로드합니다.

## Pipeline Flow

```
[1. Music Generation (Pluggable)] → [2. Video Clip (Pluggable)] → [3. Thumbnail (Gemini)]
                                        │                        │
                                        └────────┬───────────────┘
                                                  ▼
                              [4. Video Editing (FFmpeg)]
                                                  │
                                                  ▼
                              [5. YouTube Upload (Data API v3)]
                                                  │
                                                  ▼
                              [6. Notify + Cleanup]
```

## Tech Stack

- **Language**: Python 3.12+
- **Video Processing**: FFmpeg (subprocess)
- **Music**: Pluggable (implement your own `MusicGenerator`)
- **Thumbnails**: Google Gemini (free tier)
- **Upload**: YouTube Data API v3
- **Config**: .env (secrets) + config.yaml (settings)

## Key Design Patterns

- **Protocol-based abstraction**: Video/Thumbnail generators are swappable via `typing.Protocol`
- **Checkpoint/Resume**: Each pipeline stage saves state to `run_state.json`
- **Factory pattern**: `config.yaml`의 provider 값으로 서비스 ��스턴스 결정

## Directory Layout

- `src/dreamcore/` — 메인 소스 코드
- `src/dreamcore/interfaces/` — Protocol 인터페이스 (서비스 교체용)
- `src/dreamcore/editing/` — FFmpeg 기반 영상/오디오 처리
- `templates/` — Jinja2 메타데이터 템플릿
- `workspace/` — 런타임 작업 공간 (gitignored)
- `docs/` — 하네스 엔지니어링 문서
