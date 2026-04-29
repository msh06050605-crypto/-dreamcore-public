# YouTube Data API v3 Reference

## 설정

1. Google Cloud Console에서 프로젝트 생성
2. YouTube Data API v3 활성화
3. OAuth 2.0 클라이언트 ID 생성 (데스크탑 앱)
4. redirect URI에 `http://localhost:8090` 추가
5. .env에 CLIENT_ID, CLIENT_SECRET 설정
6. `python scripts/test_youtube_auth.py` 실행

## 쿼터

- 일일 기본: 10,000 units
- 업로드 1회: 1,600 units
- 하루 최대 업로드: 6개
- 월 10개 업로드: 충분

## 업로드 제한

- 최대 파일 크기: 256GB
- 최대 길이: 12시간
- 15분 이상: 전화번호 인증 필요
