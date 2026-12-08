import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useSQLiteContext } from 'expo-sqlite';
import { useState } from 'react';
import {
  Alert,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  TextInput,
  View,
} from 'react-native';

import { CameraModal } from '@/components/camera-modal';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Accent, Spacing } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';
import { addDays, formatDateKey, toDateKey } from '@/lib/date';
import { insertDiary } from '@/lib/db';
import { savePhoto } from '@/lib/photo-storage';

const MEMO_MAX = 100;

export default function WriteScreen() {
  const db = useSQLiteContext();
  const theme = useTheme();
  const today = toDateKey(new Date());
  const [photo, setPhoto] = useState<string | null>(null);
  const [memo, setMemo] = useState('');
  const [date, setDate] = useState(today);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  async function pickFromLibrary() {
    // 문서: 사진첩 열기에는 권한 요청이 필요 없다
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      quality: 0.7,
    });
    if (!result.canceled) setPhoto(result.assets[0].uri);
  }

  async function save() {
    if (!photo) return Alert.alert('사진을 먼저 골라 주세요.');
    if (!memo.trim()) return Alert.alert('한 줄 메모를 적어 주세요.');
    setSaving(true);
    try {
      const key = await savePhoto(photo);
      const id = await insertDiary(db, { photo: key, memo: memo.trim(), date });
      router.replace({ pathname: '/diary/[id]', params: { id: String(id) } });
    } catch (e) {
      Alert.alert(`저장하지 못했어요: ${String(e)}`);
      setSaving(false);
    }
  }

  return (
    <ThemedView style={styles.container}>
      <KeyboardAvoidingView
        style={styles.container}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <View style={[styles.photoBox, { backgroundColor: theme.backgroundElement }]}>
            {photo ? (
              <Image source={{ uri: photo }} style={styles.photo} contentFit="cover" />
            ) : (
              <ThemedText themeColor="textSecondary">사진이 아직 없어요</ThemedText>
            )}
          </View>

          <View style={styles.row}>
            <Pressable
              style={[styles.outlineButton, { borderColor: Accent }]}
              onPress={() => setCameraOpen(true)}>
              <ThemedText style={{ color: Accent, fontWeight: 700 }}>📷 사진 찍기</ThemedText>
            </Pressable>
            <Pressable
              style={[styles.outlineButton, { borderColor: Accent }]}
              onPress={pickFromLibrary}>
              <ThemedText style={{ color: Accent, fontWeight: 700 }}>🖼️ 사진첩</ThemedText>
            </Pressable>
          </View>

          <View style={styles.dateRow}>
            <Pressable hitSlop={12} onPress={() => setDate((d) => addDays(d, -1))}>
              <ThemedText type="subtitle">‹</ThemedText>
            </Pressable>
            <ThemedText type="smallBold">{formatDateKey(date)}</ThemedText>
            <Pressable
              hitSlop={12}
              disabled={date >= today}
              onPress={() => setDate((d) => addDays(d, 1))}>
              <ThemedText type="subtitle" style={date >= today && { opacity: 0.2 }}>
                ›
              </ThemedText>
            </Pressable>
          </View>

          <TextInput
            value={memo}
            onChangeText={setMemo}
            placeholder="오늘을 한 줄로 남겨 보세요"
            placeholderTextColor={theme.textSecondary}
            maxLength={MEMO_MAX}
            style={[
              styles.input,
              { color: theme.text, backgroundColor: theme.backgroundElement },
            ]}
          />
          <ThemedText type="small" themeColor="textSecondary" style={styles.counter}>
            {memo.length} / {MEMO_MAX}
          </ThemedText>

          <Pressable
            style={({ pressed }) => [
              styles.saveButton,
              (pressed || saving) && { opacity: 0.7 },
            ]}
            disabled={saving}
            onPress={save}>
            <ThemedText style={styles.saveText}>{saving ? '저장 중…' : '저장하기'}</ThemedText>
          </Pressable>
        </ScrollView>
      </KeyboardAvoidingView>

      <CameraModal
        visible={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCaptured={(uri) => {
          setPhoto(uri);
          setCameraOpen(false);
        }}
      />
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: Spacing.three, gap: Spacing.three },
  photoBox: {
    aspectRatio: 1,
    borderRadius: Spacing.three,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
  },
  photo: { width: '100%', height: '100%' },
  row: { flexDirection: 'row', gap: Spacing.two },
  outlineButton: {
    flex: 1,
    borderWidth: 2,
    borderRadius: Spacing.three,
    paddingVertical: Spacing.three,
    alignItems: 'center',
  },
  dateRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: Spacing.two,
  },
  input: {
    borderRadius: Spacing.three,
    paddingHorizontal: Spacing.three,
    paddingVertical: Spacing.three,
    fontSize: 16,
  },
  counter: { alignSelf: 'flex-end', marginTop: -Spacing.two },
  saveButton: {
    backgroundColor: Accent,
    borderRadius: Spacing.three,
    paddingVertical: Spacing.three,
    alignItems: 'center',
  },
  saveText: { color: '#fff', fontWeight: 700 },
});
