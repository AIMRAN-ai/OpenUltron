import { useState } from 'react';
import { CircleStop, Pause, Play, Send, StepForward } from 'lucide-react';

import { authHeaders } from '../lib/api';
import { privateInput, privateNotice } from '../lib/privateInput';

export type PilotTask = { id: string; revision: number; paused: boolean };

export function PilotControls({ task, status, refresh }: {
  task: PilotTask;
  status: string;
  refresh: () => void;
}) {
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const send = async (action: 'pause' | 'resume' | 'step' | 'stop' | 'change') => {
    const goal = action === 'change' ? draft.trim() : '';
    if (privateInput(goal)) {
      setDraft('');
      setMessage(privateNotice);
      return;
    }
    setBusy(true);
    setMessage('');
    try {
      const response = await fetch('/v1/ultron/pilot/control', {
        method: 'POST',
        headers: { ...authHeaders(), 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_id: task.id, action, goal }),
      });
      if (!response.ok) {
        setMessage('Request declined. Check the task and keep private data out of instructions.');
      } else {
        if (goal) setDraft('');
        setMessage((await response.json()).message);
      }
    } catch {
      setMessage('No response. Press Escape twice to stop Pilot.');
    } finally {
      setBusy(false);
      refresh();
    }
  };
  return (
    <section className="jv-flight" aria-label="Pilot task">
      <div className="jv-flight-tools">
        <strong>{task.paused ? 'Paused' : status}</strong>
        <button type="button" disabled={busy} onClick={() => void send(task.paused ? 'resume' : 'pause')}>
          {task.paused ? <Play size={15}/> : <Pause size={15}/>}
          {task.paused ? 'Resume' : 'Pause'}
        </button>
        {task.paused && <button type="button" disabled={busy} onClick={() => void send('step')}>
          <StepForward size={15}/> One step
        </button>}
        <button type="button" onClick={() => void send('stop')}><CircleStop size={15}/> Stop</button>
      </div>
      {task.paused && (
        <form onSubmit={e => { e.preventDefault(); void send('change'); }}>
          <input aria-label="Replace task goal" placeholder="New goal for this task" autoComplete="off"
            onPaste={e => { e.preventDefault(); setMessage(privateNotice); }}
            onDrop={e => { e.preventDefault(); setMessage(privateNotice); }}
            value={draft} maxLength={500} onChange={e => setDraft(e.target.value)} />
          <button disabled={busy || !draft.trim()}><Send size={14}/> Change goal</button>
        </form>
      )}
      {message && <small role="status">{message}</small>}
    </section>
  );
}
