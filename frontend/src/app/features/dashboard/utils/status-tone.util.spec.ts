import {
  labelForBoolean,
  marketConnectionLabel,
  orchestratorStateLabel,
  toneForBoolean,
  toneForStatus,
} from '@features/dashboard/utils/status-tone.util';

describe('status-tone.util', () => {
  describe('toneForStatus', () => {
    it('maps every dashboard status label to its expected tone', () => {
      expect(toneForStatus('Healthy')).toBe('success');
      expect(toneForStatus('Running')).toBe('success');
      expect(toneForStatus('Connecting')).toBe('info');
      expect(toneForStatus('Warning')).toBe('warning');
      expect(toneForStatus('Reconnecting')).toBe('warning');
      expect(toneForStatus('Paused')).toBe('warning');
      expect(toneForStatus('Critical')).toBe('danger');
      expect(toneForStatus('Offline')).toBe('danger');
      expect(toneForStatus('Disconnected')).toBe('danger');
      expect(toneForStatus('Stopped')).toBe('neutral');
      expect(toneForStatus('Unknown')).toBe('neutral');
    });
  });

  describe('toneForBoolean', () => {
    it('is success for true, danger for false, neutral for null/undefined', () => {
      expect(toneForBoolean(true)).toBe('success');
      expect(toneForBoolean(false)).toBe('danger');
      expect(toneForBoolean(null)).toBe('neutral');
      expect(toneForBoolean(undefined)).toBe('neutral');
    });
  });

  describe('labelForBoolean', () => {
    it('resolves true/false to the given labels and null/undefined to Unknown', () => {
      expect(labelForBoolean(true, 'Healthy', 'Critical')).toBe('Healthy');
      expect(labelForBoolean(false, 'Healthy', 'Critical')).toBe('Critical');
      expect(labelForBoolean(null, 'Healthy', 'Critical')).toBe('Unknown');
      expect(labelForBoolean(undefined, 'Healthy', 'Critical')).toBe('Unknown');
    });
  });

  describe('orchestratorStateLabel', () => {
    it('maps every OrchestratorState to the expected dashboard label', () => {
      expect(orchestratorStateLabel('RUNNING')).toBe('Running');
      expect(orchestratorStateLabel('PAUSED')).toBe('Paused');
      expect(orchestratorStateLabel('STARTING')).toBe('Connecting');
      expect(orchestratorStateLabel('RECOVERING')).toBe('Connecting');
      expect(orchestratorStateLabel('INITIALIZING')).toBe('Connecting');
      expect(orchestratorStateLabel('STOPPING')).toBe('Stopped');
      expect(orchestratorStateLabel('STOPPED')).toBe('Stopped');
      expect(orchestratorStateLabel('READY')).toBe('Stopped');
      expect(orchestratorStateLabel('FAILED')).toBe('Critical');
    });
  });

  describe('marketConnectionLabel', () => {
    it('maps every MarketConnectionState to the expected dashboard label', () => {
      expect(marketConnectionLabel('CONNECTED')).toBe('Healthy');
      expect(marketConnectionLabel('CONNECTING')).toBe('Connecting');
      expect(marketConnectionLabel('RECONNECTING')).toBe('Reconnecting');
      expect(marketConnectionLabel('DISCONNECTED')).toBe('Disconnected');
      expect(marketConnectionLabel('STOPPING')).toBe('Stopped');
    });
  });
});
