import {statusView} from '../src/status';

const base = {error: null, muted: false, pcMuted: false};

describe('statusView', () => {
  it('maps every state', () => {
    expect(statusView({...base, state: 'idle'})).toEqual({
      tone: 'idle',
      label: 'Stopped',
    });
    expect(statusView({...base, state: 'connecting'})).toEqual({
      tone: 'pending',
      label: 'Connecting to PC...',
    });
    expect(statusView({...base, state: 'streaming'})).toEqual({
      tone: 'success',
      label: 'Streaming',
    });
    expect(statusView({...base, state: 'reconnecting', error: 'network'})).toEqual(
      {tone: 'pending', label: 'Reconnecting...'},
    );
    expect(statusView({...base, state: 'error', error: 'auth'})).toEqual({
      tone: 'error',
      label: 'Auth failed: check the token',
    });
  });

  it('shows mic unavailable while streaming', () => {
    expect(
      statusView({...base, state: 'streaming', error: 'mic_unavailable'}),
    ).toEqual({tone: 'error', label: 'Mic unavailable'});
  });

  it('adds a Muted label', () => {
    expect(statusView({...base, state: 'streaming', muted: true}).label).toBe(
      'Streaming - Muted',
    );
    expect(statusView({...base, state: 'streaming', pcMuted: true}).label).toBe(
      'Streaming - Muted',
    );
  });

  it('handles no state yet', () => {
    expect(statusView(null).label).toBe('Stopped');
  });
});
