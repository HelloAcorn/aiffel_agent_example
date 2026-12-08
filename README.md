# 사진 일기 — Expo 실습 참고 예제

사진 한 장과 한 줄 메모를 날짜와 함께 폰에 저장하는 앱입니다. 실습을 먼저 해 본 뒤, 화면 이동·기기 기능·저장 코드를 어디에 두었는지 비교해 보세요.

## 폰에서 실행

Node.js LTS와 Expo SDK 58을 지원하는 [Expo Go](https://expo.dev/go)가 필요합니다. 저장소 폴더에서 실행하세요.

```powershell
npm ci
npx expo start --go
```

컴퓨터와 폰을 같은 Wi-Fi에 연결합니다. Android는 Expo Go의 **Scan QR code**, iPhone은 기본 카메라로 터미널의 QR을 엽니다. PowerShell에서 `.ps1` 실행이 막히면 [개발 환경 안내](docs/01-개발환경-설치.md)를 참고하세요.

## 구조 둘러보기

- [`docs/00-목차.md`](docs/00-목차.md): 실행부터 화면, 카메라, 저장까지
- `src/app/`: 목록, 작성, 상세 화면과 화면 이동
- `src/components/camera-modal.tsx`: 카메라 화면과 권한 처리
- `src/lib/`: SQLite와 사진 파일 저장

백엔드 없이 기기에 저장합니다. 이 예제는 Expo Go 실행용이며, 독립 설치 파일이나 스토어 배포 설정은 포함하지 않습니다.

직접 추가한 앱 코드와 문서는 [MIT 라이선스](LICENSE)로 제공하며, Expo 템플릿의 기존 고지도 유지합니다. 캡처와 그림은 구조를 보여 주는 참고 자료입니다.
