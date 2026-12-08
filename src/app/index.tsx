import { Image } from 'expo-image';
import { router, useFocusEffect } from 'expo-router';
import { useSQLiteContext } from 'expo-sqlite';
import { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Accent, Spacing } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';
import { formatDateKey } from '@/lib/date';
import { type Diary, listDiaries } from '@/lib/db';
import { photoUri } from '@/lib/photo-storage';

export default function DiaryListScreen() {
  const db = useSQLiteContext();
  const theme = useTheme();
  const [diaries, setDiaries] = useState<Diary[] | null>(null);

  // 작성·삭제 후 돌아오면 다시 읽는다
  useFocusEffect(
    useCallback(() => {
      listDiaries(db).then(setDiaries);
    }, [db]),
  );

  return (
    <ThemedView style={styles.container}>
      <FlatList
        data={diaries ?? []}
        keyExtractor={(item) => String(item.id)}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          diaries ? (
            <View style={styles.empty}>
              <ThemedText type="subtitle">아직 일기가 없어요</ThemedText>
              <ThemedText themeColor="textSecondary">
                아래 버튼으로 오늘의 사진 한 장을 남겨 보세요.
              </ThemedText>
            </View>
          ) : undefined
        }
        renderItem={({ item }) => (
          <Pressable
            onPress={() =>
              router.push({ pathname: '/diary/[id]', params: { id: String(item.id) } })
            }
            style={({ pressed }) => [
              styles.card,
              { backgroundColor: theme.backgroundElement },
              pressed && { opacity: 0.7 },
            ]}>
            <Image source={{ uri: photoUri(item.photo) }} style={styles.thumb} contentFit="cover" />
            <View style={styles.cardText}>
              <ThemedText type="smallBold" themeColor="textSecondary">
                {formatDateKey(item.date)}
              </ThemedText>
              <ThemedText numberOfLines={2}>{item.memo}</ThemedText>
            </View>
          </Pressable>
        )}
      />
      <SafeAreaView edges={['bottom']} style={styles.fabArea}>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/write')}
          style={({ pressed }) => [styles.fab, pressed && { opacity: 0.8 }]}>
          <ThemedText style={styles.fabText}>＋ 새 일기</ThemedText>
        </Pressable>
      </SafeAreaView>
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  list: { padding: Spacing.three, gap: Spacing.three, paddingBottom: 120 },
  empty: { alignItems: 'center', gap: Spacing.two, marginTop: Spacing.six },
  card: {
    flexDirection: 'row',
    borderRadius: Spacing.three,
    overflow: 'hidden',
  },
  thumb: { width: 96, height: 96 },
  cardText: { flex: 1, padding: Spacing.three, gap: Spacing.one, justifyContent: 'center' },
  fabArea: { position: 'absolute', left: 0, right: 0, bottom: 0, alignItems: 'center' },
  fab: {
    backgroundColor: Accent,
    paddingHorizontal: Spacing.four,
    paddingVertical: Spacing.three,
    borderRadius: 999,
    marginBottom: Spacing.four,
  },
  fabText: { color: '#fff', fontWeight: 700 },
});
