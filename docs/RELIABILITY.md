# RELIABILITY

## Known Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| 음악 생성기 실패 | 음악 생성 중단 | 인증/네트워크 재시도, 만료 감지 알림 |
| Gemini 한도 변경 | 썸네일 생성 불가 | 서비스 교체 가능 구조 |
| YouTube Content ID | 수익화 영향 | 고유한 프롬프트 사용 |
| YouTube AI 정책 변경 | 수익화 거부 | 정책 모니터링 + AI 공개 |
| 디스크 공간 부족 | 렌더링 실패 | 사전 공간 체크 |

## Checkpoint/Resume

- 각 스테이지 완료 시 `run_state.json`에 기록
- 실패 시 완료된 스테이지 건너뛰고 재개
