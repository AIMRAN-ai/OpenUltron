import { expect, it } from 'vitest';
import { pilotProgress } from './desktopPilot';

it('supports older servers without counters', () => {
  expect(pilotProgress({ pilot_step: 2 })).toBe('');
});

it('shows attempted actions separately from model turns and excludes arguments', () => {
  expect(pilotProgress({
    pilot_action_limit: 24, pilot_round_limit: 8, pilot_step: 2, pilot_round: 1,
    pilot_recent: ['open', 'type', 'type "private text"'],
  })).toBe('2/24 actions · 1/8 turns. Recent attempts: open → type.');
});
