# SECURITY

## Secrets Management

- 모든 시크릿은 `.env` 파일에만 저장
- `.env`는 `.gitignore`에 포함
- `.env.example`로 필요한 변수 문서화

## Protected Secrets

| Secret | Purpose |
|--------|---------|
| MUSIC_API_KEY | (Optional) 음악 생성 서비스 인증 |
| GEMINI_API_KEY | Gemini 이미지 생성 |
| GOOGLE_CLIENT_ID/SECRET | YouTube OAuth2 |
| YOUTUBE_CHANNEL_ID | 업로드 대상 채널 |

## OAuth2 Token

- `.youtube_token.json`에 리프레시 토큰 저장
- `.gitignore`에 포함
- 테스트 모드 (본인 계정만 사용)
