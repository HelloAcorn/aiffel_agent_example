import { CameraView, type CameraType, useCameraPermissions } from 'expo-camera';
import { useRef, useState } from 'react';
import { Linking, Modal, Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ThemedText } from '@/components/themed-text';
import { Accent, Spacing } from '@/constants/theme';

type Props = {
  visible: boolean;
  onClose: () => void;
  onCaptured: (uri: string) => void;
};

/**
 * 권한 흐름: 아직 모름(null) → 물어볼 수 있음(요청 버튼) → 허용(카메라) / 다시 묻지 않음(설정 열기)
 */
export function CameraModal({ visible, onClose, onCaptured }: Props) {
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef<CameraView>(null);
  const [facing, setFacing] = useState<CameraType>('back');
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);

  async function takePicture() {
    if (!cameraRef.current || !ready || busy) return;
    setBusy(true);
    try {
      const picture = await cameraRef.current.takePictureAsync({ quality: 0.7 });
      if (picture?.uri) onCaptured(picture.uri);
    } finally {
      setBusy(false);
    }
  }

  let body: React.ReactNode;
  if (!permission) {
    body = <ThemedText style={styles.light}>카메라 권한 확인 중…</ThemedText>;
  } else if (!permission.granted) {
    body = (
      <View style={styles.center}>
        <ThemedText style={styles.light}>사진을 찍으려면 카메라 권한이 필요해요.</ThemedText>
        {permission.canAskAgain ? (
          <Pressable style={styles.button} onPress={requestPermission}>
            <ThemedText style={styles.buttonText}>권한 허용하기</ThemedText>
          </Pressable>
        ) : (
          <Pressable style={styles.button} onPress={() => Linking.openSettings()}>
            <ThemedText style={styles.buttonText}>설정에서 권한 켜기</ThemedText>
          </Pressable>
        )}
      </View>
    );
  } else {
    body = (
      <>
        <CameraView
          ref={cameraRef}
          style={StyleSheet.absoluteFill}
          facing={facing}
          onCameraReady={() => setReady(true)}
        />
        <View style={styles.controls}>
          <Pressable
            style={styles.smallButton}
            onPress={() => setFacing((f) => (f === 'back' ? 'front' : 'back'))}>
            <ThemedText style={styles.light}>전환</ThemedText>
          </Pressable>
          <Pressable
            accessibilityLabel="사진 찍기"
            style={({ pressed }) => [styles.shutter, (pressed || busy) && { opacity: 0.6 }]}
            onPress={takePicture}
          />
          <View style={styles.smallButton} />
        </View>
      </>
    );
  }

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <View style={styles.container}>
        {body}
        <SafeAreaView edges={['top']} style={styles.topBar}>
          <Pressable style={styles.smallButton} onPress={onClose}>
            <ThemedText style={styles.light}>닫기</ThemedText>
          </Pressable>
        </SafeAreaView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#000', justifyContent: 'center', alignItems: 'center' },
  center: { alignItems: 'center', gap: Spacing.three, padding: Spacing.four },
  light: { color: '#fff' },
  button: {
    backgroundColor: Accent,
    paddingHorizontal: Spacing.four,
    paddingVertical: Spacing.three,
    borderRadius: 999,
  },
  buttonText: { color: '#fff', fontWeight: 700 },
  topBar: { position: 'absolute', top: 0, left: Spacing.three },
  controls: {
    position: 'absolute',
    bottom: Spacing.six,
    left: 0,
    right: 0,
    flexDirection: 'row',
    justifyContent: 'space-around',
    alignItems: 'center',
  },
  smallButton: { minWidth: 64, padding: Spacing.two, alignItems: 'center' },
  shutter: {
    width: 76,
    height: 76,
    borderRadius: 38,
    backgroundColor: '#fff',
    borderWidth: 6,
    borderColor: 'rgba(255,255,255,0.4)',
  },
});
