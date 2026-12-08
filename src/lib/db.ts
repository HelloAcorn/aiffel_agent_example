import type { SQLiteDatabase } from 'expo-sqlite';

export const DATABASE_NAME = 'diary.db';
const DATABASE_VERSION = 1;

/** 일기 한 편. photo는 앱의 문서 폴더에 저장한 사진 파일 이름이다. */
export type Diary = {
  id: number;
  photo: string;
  memo: string;
  date: string; // YYYY-MM-DD
  created_at: string; // ISO 시각
};

/** SQLiteProvider onInit: 앱 시작 때 한 번, 화면보다 먼저 실행된다 */
export async function migrateDbIfNeeded(db: SQLiteDatabase) {
  const row = await db.getFirstAsync<{ user_version: number }>('PRAGMA user_version');
  const currentVersion = row?.user_version ?? 0;
  if (currentVersion >= DATABASE_VERSION) return;

  if (currentVersion === 0) {
    await db.execAsync(`
      PRAGMA journal_mode = 'wal';
      CREATE TABLE IF NOT EXISTS diaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        photo TEXT NOT NULL,
        memo TEXT NOT NULL,
        date TEXT NOT NULL,
        created_at TEXT NOT NULL
      );
    `);
  }
  await db.execAsync(`PRAGMA user_version = ${DATABASE_VERSION}`);
}

export function listDiaries(db: SQLiteDatabase) {
  return db.getAllAsync<Diary>('SELECT * FROM diaries ORDER BY date DESC, id DESC');
}

export function getDiary(db: SQLiteDatabase, id: number) {
  return db.getFirstAsync<Diary>('SELECT * FROM diaries WHERE id = ?', id);
}

export async function insertDiary(
  db: SQLiteDatabase,
  diary: Pick<Diary, 'photo' | 'memo' | 'date'>,
) {
  const result = await db.runAsync(
    'INSERT INTO diaries (photo, memo, date, created_at) VALUES (?, ?, ?, ?)',
    diary.photo,
    diary.memo,
    diary.date,
    new Date().toISOString(),
  );
  return result.lastInsertRowId;
}

export async function deleteDiary(db: SQLiteDatabase, id: number) {
  await db.runAsync('DELETE FROM diaries WHERE id = ?', id);
}
