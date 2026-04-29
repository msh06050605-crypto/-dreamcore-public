# AGENTS

## Pipeline Orchestrator
- 전체 파이프라인 실행 및 체크포인트 관리
- 서비스 팩토리를 통한 provider 인스턴스화

## Music Generator (Pluggable)
- Protocol 기반 추상화 — 사용자가 직접 구현
- 기본값은 `PlaceholderMusicGenerator` (NotImplementedError)
- `dreamcore.interfaces.music_generator.MusicGenerator` 프로토콜 만족하면 어떤 음원 소스든 연결 가능

## Video Generator (Swappable)
- 영상 클립 생성 (Manual / TBD)
- Protocol 기반 서비스 교체 가능

## Thumbnail Generator (Swappable)
- 썸네일 이미지 생성 (Gemini / TBD)
- Protocol 기반 서비스 교체 가능

## Video Editor (FFmpeg)
- 오디오 크로스페이드 병합
- 비디오 핑퐁 루프 + 1080p 업스케일
- 최종 합성

## YouTube Uploader
- OAuth2 인증
- 메타데이터 템플릿 렌더링
- 리줌어블 업로드

## Notifier
- 인증 만료 알림
- 에러 알림
- 업로드 완료 알림
