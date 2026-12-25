import React, {useEffect, useState} from 'react';
import {Pressable, PermissionsAndroid, Platform, View} from 'react-native';
import NativeAudioHereStream from '../../specs/NativeAudioHereStream';
import {
  DEFAULT_SETTINGS,
  loadSettings,
  saveSettings,
  Settings,
  streamTarget,
} from '../settings';
import {parsePairingUri} from '../pairing';
import {useStreamState} from '../useStreamState';
import {StatusDot} from '../components/StatusDot';
import {LevelBars} from '../components/LevelBars';
import {
  AppButton,
  AppCard,
  AppIcon,
  AppMicButton,
  AppPageHeader,
  AppSegmented,
  AppSwitch,
  AppText,
  AppTextInput,
  Screen,
} from '../ui';
import {THEME_PREFS} from '../themePrefs';
import {makeStyles, tokens, useColors, useThemePref} from '../theme';

const useStyles = makeStyles(c => ({
  row: {flexDirection: 'row', gap: tokens.spacing.sm},
  flex: {flex: 1},
  pcRow: {
    minHeight: tokens.details.rowHeight,
    paddingHorizontal: tokens.details.paddingHorizontal,
    justifyContent: 'center',
    borderBottomWidth: tokens.details.borderWidth,
    borderColor: c.details.borderColor,
    borderRadius: tokens.details.radius,
  },
  badge: {
    width: tokens.iconButton.size,
    height: tokens.iconButton.size,
    borderRadius: tokens.iconButton.radius,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.surfaceMuted,
  },
  statusRow: {flexDirection: 'row', alignItems: 'center', gap: tokens.spacing.lg},
  statusText: {flex: 1, gap: tokens.spacing.md},
  pcRowPressed: {backgroundColor: c.details.pressedBackground},
}));

export default function MainScreen() {
  const [s, setS] = useState<Settings>(DEFAULT_SETTINGS);
  const [loaded, setLoaded] = useState(false);
  const [startError, setStartError] = useState('');
  const [pcs, setPcs] = useState<
    Array<{name: string; host: string; port: number}>
  >([]);
  const [finding, setFinding] = useState(false);
  const st = useStreamState();
  const styles = useStyles();
  const c = useColors();
  const {pref, setPref} = useThemePref();

  useEffect(() => {
    loadSettings().then(v => {
      setS(v);
      setLoaded(true);
    });
  }, []);

  const update = (patch: Partial<Settings>) => {
    const next = {...s, ...patch};
    setS(next);
    if (loaded) {
      saveSettings(next).catch(() => {});
    }
  };

  const onScan = async () => {
    setStartError('');
    try {
      const raw = await NativeAudioHereStream.scanQr();
      if (raw === null) {
        return;
      }
      const p = parsePairingUri(raw);
      if (!p) {
        setStartError('Not an Audio Here QR code');
        return;
      }
      update(p);
    } catch (e) {
      setStartError(String(e));
    }
  };

  const onFind = async () => {
    setStartError('');
    setFinding(true);
    try {
      setPcs(await NativeAudioHereStream.discover(3000));
    } catch (e) {
      setStartError(String(e));
    } finally {
      setFinding(false);
    }
  };

  const running = !!st && st.state !== 'idle' && st.state !== 'error';
  const usb = s.connection === 'usb';

  const onStart = async () => {
    setStartError('');
    try {
      if (s.source === 'mic') {
        const r = await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
        );
        if (r !== PermissionsAndroid.RESULTS.GRANTED) {
          setStartError('Microphone permission denied');
          return;
        }
      }
      if (Platform.OS === 'android' && Number(Platform.Version) >= 33) {
        // Optional: the service still runs if denied, only the notification is hidden.
        await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS,
        );
      }
      await NativeAudioHereStream.start({
        ...streamTarget(s),
        token: s.token,
        source: s.source,
        voiceProcessing: s.voiceProcessing,
      });
    } catch (e) {
      setStartError(String(e));
    }
  };

  return (
    <Screen>
      <AppPageHeader
        title="Audio Here"
        subtitle="Use this phone as your PC microphone"
        trailing={
          <View style={styles.badge}>
            <AppIcon
              name={st?.muted || st?.pcMuted ? 'mic-off' : 'mic'}
              size={tokens.iconButton.iconSize}
              color={c.text}
            />
          </View>
        }
      />
      <AppCard>
        <View style={styles.statusRow}>
          <View style={styles.statusText}>
            <StatusDot st={st} />
            <LevelBars
              sample={st}
              level={st?.level ?? 0}
              streaming={st?.state === 'streaming'}
              muted={!!(st?.muted || st?.pcMuted)}
            />
            <AppText variant="caption" tone="muted">
              {st
                ? `rtt ${st.rttMs} ms  buf ${st.bufMs} ms  lost ${st.lost}`
                : ''}
            </AppText>
          </View>
          <AppMicButton
            accessibilityLabel="Start"
            onPress={onStart}
            disabled={running}
          />
        </View>
      </AppCard>
      <AppCard>
        <AppText variant="overline" tone="muted">
          PC
        </AppText>
        <AppSegmented
          value={s.connection}
          onChange={connection => update({connection})}
          options={[
            {value: 'wifi', label: 'Wi-Fi'},
            {value: 'usb', label: 'USB (adb)'},
          ]}
        />
        {usb ? (
          <AppText variant="caption" tone="muted">
            Connect the cable and run "audiohere usb" on the PC.
          </AppText>
        ) : (
          <AppTextInput
            label="PC address"
            placeholder="PC address"
            autoCapitalize="none"
            autoCorrect={false}
            value={s.host}
            onChangeText={host => update({host})}
          />
        )}
        <AppTextInput
          label="Port"
          placeholder="Port"
          keyboardType="number-pad"
          value={String(s.port)}
          onChangeText={t => update({port: parseInt(t, 10) || 0})}
        />
        <AppTextInput
          label="Token"
          placeholder="Token"
          autoCapitalize="characters"
          autoCorrect={false}
          value={s.token}
          onChangeText={token => update({token})}
        />
        <View style={styles.row}>
          <AppButton
            variant="secondary"
            style={styles.flex}
            title="Scan QR"
            onPress={onScan}
            disabled={running}
          />
          {usb ? null : (
            <AppButton
              variant="secondary"
              style={styles.flex}
              title={finding ? 'Searching...' : 'Find PCs'}
              loading={finding}
              onPress={onFind}
              disabled={running || finding}
            />
          )}
        </View>
        {(usb ? [] : pcs).map(pc => (
          <Pressable
            key={`${pc.host}:${pc.port}`}
            style={({pressed}) => [styles.pcRow, pressed && styles.pcRowPressed]}
            onPress={() => update({host: pc.host, port: pc.port})}>
            <AppText variant="bodyMedium">
              {pc.name} ({pc.host}:{pc.port})
            </AppText>
          </Pressable>
        ))}
      </AppCard>
      <AppCard>
        <AppSwitch
          label="Test tone"
          value={s.source === 'tone'}
          onValueChange={v => update({source: v ? 'tone' : 'mic'})}
        />
        <AppSwitch
          label="Noise suppression / echo cancel"
          value={s.voiceProcessing}
          onValueChange={v => update({voiceProcessing: v})}
        />
      </AppCard>
      <AppCard>
        <AppText variant="overline" tone="muted">
          Appearance
        </AppText>
        <AppSegmented
          value={pref}
          onChange={setPref}
          options={THEME_PREFS.map(v => ({
            value: v,
            label: v === 'system' ? 'System' : v === 'light' ? 'Light' : 'Dark',
          }))}
        />
      </AppCard>
      <View style={styles.row}>
        <AppButton
          variant="secondary"
          style={styles.flex}
          title="Stop"
          onPress={() => NativeAudioHereStream.stop()}
          disabled={!running && st?.state !== 'error'}
        />
        <AppButton
          variant="secondary"
          style={styles.flex}
          title={st?.muted ? 'Unmute' : 'Mute'}
          onPress={() => NativeAudioHereStream.setMute(!st?.muted)}
          disabled={!running}
        />
      </View>
      {startError ? (
        <AppText tone="error" accessibilityLiveRegion="polite">
          {startError}
        </AppText>
      ) : null}
    </Screen>
  );
}
