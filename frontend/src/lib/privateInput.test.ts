import { describe, expect, it } from 'vitest';
import { privateInput } from './privateInput';

describe('private input', () => {
  it.each(['my password is example', 'OTP 123456', '4111-1111-1111-1111', 'CVV: 987',
    'https://user:example@test.invalid', 'sk-abcdefghijklmno', 'API_KEY=fixture',
    '-----BEGIN PRIVATE KEY-----'])('holds private material (%#)', text => {
    expect(privateInput(text)).toBe(true);
  });
  it.each(['open calculator', 'add 21 and 42', 'how do I reset my password?', 'open VS Code'])(
    'allows ordinary tasks (%#)', text => expect(privateInput(text)).toBe(false),
  );
});
