import type {TurboModule} from 'react-native';
import {TurboModuleRegistry} from 'react-native';

export interface Spec extends TurboModule {
  start(cfg: {
    host: string;
    port: number;
    token: string;
    source: 'mic' | 'tone';
    voiceProcessing: boolean;
    mode: 'mic' | 'speaker';
  }): Promise<void>;
  stop(): Promise<void>;
  setMute(on: boolean): void;
  getState(): Promise<{
    state: 'idle' | 'connecting' | 'streaming' | 'reconnecting' | 'error';
    error: string | null;
    rttMs: number;
    bufMs: number;
    lost: number;
    late: number;
    pcMuted: boolean;
    muted: boolean;
    level: number;
    mode: 'mic' | 'speaker';
  }>;
  scanQr(): Promise<string | null>;
  discover(
    timeoutMs: number,
  ): Promise<Array<{name: string; host: string; port: number}>>;
}

export default TurboModuleRegistry.getEnforcing<Spec>('NativeAudioHereStream');
