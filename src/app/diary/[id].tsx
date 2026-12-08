import { Image } from 'expo-image';
import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useSQLiteContext } from 'expo-sqlite';
import { useEffect, useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet } from 'react-native';

import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Spacing } from '@/constants/theme';
import { formatDateKey } from '@/lib/date';
import { type Diary, deleteDiary, getDiary } from '@/lib/db';
import { deletePhoto, photoUri } from '@/lib/photo-storage';

function confirmDelete(onYes: () => void) {
  Alert.alert('이 일기를 지울까요?', '사진 파일도 함께 지워져요.', [
    { text: '취소', style: 'cancel' },
    { text: '지우기', style: 'destructive', onPress: onYes },
  ]);
}

export default function DiaryDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const db = useSQLiteContext();
  const [diary, setDiary] = useState<Diary | null | undefined>(undefined);

  useEffect(() => {
    getDiary(db, Number(id)).then(setDiary);
  }, [db, id]);

  if (diary === undefined) return <ThemedView style={styles.container} />;
  if (diary === null) {
    return (
      <ThemedView style={[styles.container, styles.center]}>
        <ThemedText>일기를 찾을 수 없어요.</ThemedText>
      </ThemedView>
    );
  }

  async function remove() {
    if (!diary) return;
    await deleteDiary(db, diary.id);
    deletePhoto(diary.photo);
    if (router.canGoBack()) router.back();
    else router.replace('/');
  }

  return (
    <ThemedView style={styles.container}>
      <Stack.Screen
        options={{
          title: formatDateKey(diary.date),
          headerRight: () => (
            <Pressable hitSlop={12} onPress={() => confirmDelete(remove)}>
              <ThemedText style={styles.delete}>삭제</ThemedText>
            </Pressable>
          ),
        }}
      />
      <ScrollView contentContainerStyle={styles.content}>
        <Image source={{ uri: photoUri(diary.photo) }} style={styles.photo} contentFit="cover" />
        <ThemedText type="smallBold" themeColor="textSecondary">
          {formatDateKey(diary.date)}
        </ThemedText>
        <ThemedText style={styles.memo}>{diary.memo}</ThemedText>
      </ScrollView>
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  center: { alignItems: 'center', justifyContent: 'center' },
  content: { padding: Spacing.three, gap: Spacing.three },
  photo: { width: '100%', aspectRatio: 1, borderRadius: Spacing.three },
  memo: { fontSize: 20, lineHeight: 30 },
  delete: { color: '#E5484D', fontWeight: 700, paddingHorizontal: Spacing.two },
});
