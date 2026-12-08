import { Directory, File, Paths } from 'expo-file-system';

/**
 * 네이티브(Expo Go): 카메라·사진첩이 준 임시 파일을 앱 문서 폴더(photos/)로 복사해 영구 보관한다.
 * DB에는 전체 경로 대신 파일 이름만 저장한다. 앱 업데이트 때 문서 폴더 경로가 바뀔 수 있기 때문.
 */
const photoDir = new Directory(Paths.document, 'photos');

export async function savePhoto(sourceUri: string): Promise<string> {
  photoDir.create({ intermediates: true, idempotent: true });
  const ext = sourceUri.split('?')[0].split('.').pop()?.toLowerCase() || 'jpg';
  const name = `${Date.now()}.${ext.length <= 4 ? ext : 'jpg'}`;
  await new File(sourceUri).copy(new File(photoDir, name));
  return name;
}

export function photoUri(key: string): string {
  return new File(photoDir, key).uri;
}

export function deletePhoto(key: string) {
  const file = new File(photoDir, key);
  if (file.exists) file.delete();
}
