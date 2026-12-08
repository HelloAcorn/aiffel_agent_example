# Expo 실습 참고 예제

**AI 서비스 인 프로덕션**의 두 노드에 대한 참고 예제입니다.

- 노드 13 — **Expo로 휴대폰 앱 만들기**
- 노드 14 — **Expo 앱 빌드하고 출시 준비하기**

사진 한 장과 한 줄 메모를 날짜와 함께 폰에 저장하는 앱입니다. 노드 13에서는 화면·카메라·저장 구조를, 노드 14에서는 빌드 전 Expo Go에서 앱을 확인하는 과정까지 참고할 수 있습니다. EAS Build 설정과 스토어 제출은 포함하지 않습니다.

## 1. 휴대폰에 Expo Go 설치

- **Android**: Google Play에서 [Expo Go](https://play.google.com/store/apps/details?id=host.exp.exponent)를 설치합니다.
- **iPhone**: App Store에서 [Expo Go](https://apps.apple.com/app/expo-go/id982107779)를 설치합니다.

이 예제는 Expo SDK 58을 사용합니다. 설치한 앱이 해당 버전을 지원하는지 [Expo Go 다운로드 페이지](https://expo.dev/go)에서 확인하세요.

## 2. 컴퓨터에서 개발 서버 실행

Node.js LTS를 설치한 뒤, 이 저장소의 `expo` 브랜치를 내려받아 프로젝트 폴더에서 실행합니다.

```powershell
npm ci
npx expo start --go
```

컴퓨터와 폰을 같은 Wi-Fi에 연결합니다. Android는 Expo Go의 **Scan QR code**, iPhone은 기본 카메라로 터미널의 QR을 엽니다. 앱을 확인하는 동안 개발 서버는 켜 둡니다. PowerShell에서 `.ps1` 실행이 막히면 [개발 환경 안내](docs/01-개발환경-설치.md)를 참고하세요.

## 구조 둘러보기

- [`docs/00-목차.md`](docs/00-목차.md): 실행부터 화면, 카메라, 저장까지
- `src/app/`: 목록, 작성, 상세 화면과 화면 이동
- `src/components/camera-modal.tsx`: 카메라 화면과 권한 처리
- `src/lib/`: SQLite와 사진 파일 저장

사진과 일기는 백엔드 없이 기기에 저장합니다.

직접 추가한 앱 코드와 문서는 [MIT 라이선스](LICENSE)로 제공하며, Expo 템플릿의 기존 고지도 유지합니다. 캡처와 그림은 구조를 보여 주는 참고 자료입니다.
