import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import { SQLiteProvider } from 'expo-sqlite';
import { useColorScheme } from 'react-native';

import { DATABASE_NAME, migrateDbIfNeeded } from '@/lib/db';

export default function RootLayout() {
  const colorScheme = useColorScheme();
  return (
    <ThemeProvider value={colorScheme === 'dark' ? DarkTheme : DefaultTheme}>
      <SQLiteProvider databaseName={DATABASE_NAME} onInit={migrateDbIfNeeded}>
        <Stack>
          <Stack.Screen name="index" options={{ title: '사진 일기' }} />
          <Stack.Screen name="write" options={{ title: '새 일기', presentation: 'modal' }} />
          <Stack.Screen name="diary/[id]" options={{ title: '일기' }} />
        </Stack>
      </SQLiteProvider>
    </ThemeProvider>
  );
}
