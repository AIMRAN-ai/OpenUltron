// Only display counts and known command kinds. Never echo command arguments.
const verbs = new Set(['open', 'click', 'point', 'type', 'press', 'scroll', 'expect', 'wait']);

type Progress = {
  pilot_step?: number;
  pilot_action_limit?: number;
  pilot_round?: number;
  pilot_round_limit?: number;
  pilot_recent?: string[];
};

export function pilotProgress(data?: Progress): string {
  if (!data?.pilot_action_limit || !data.pilot_round_limit) return '';
  const recent = Array.isArray(data.pilot_recent)
    ? data.pilot_recent.filter((verb) => verbs.has(verb)).slice(-6)
    : [];
  const counts = `${data.pilot_step ?? 0}/${data.pilot_action_limit} actions · ${data.pilot_round ?? 0}/${data.pilot_round_limit} turns`;
  return recent.length ? `${counts}. Recent attempts: ${recent.join(' → ')}.` : counts;
}
