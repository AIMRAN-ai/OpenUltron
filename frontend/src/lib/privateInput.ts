// A preflight for the HUD. The server independently checks known credentials.
export const privateNotice =
  'Private entry required. Use the trusted app for passwords or payments. For Ultron keys, run Start Ultron.cmd --setup in a local terminal.';

const labelled = /\b(?:password|passphrase|passcode|secret|api[-_ ]?key|access[-_ ]?token|private key|recovery phrase|seed phrase|bank account|routing number)(?:\s*(?:is\b|[:=])|\s+\S{6,})/i;
const code = /\b(?:pin|cvv|cvc|otp|code)\s*(?:is\s*|[:=]\s*)?\d{3,8}\b/i;
const card = /(?:^|\D)(?:\d[ -]?){12,18}\d(?!\d)/;
const token = /\b(?:(?:sk-|ghp_|github_pat_|nvapi-|AIza|Bearer\s+)[\w.-]{10,}|(?:https?|ssh|postgres(?:ql)?|mysql):\/\/[^/\s:@]+:[^/\s]+@)|-----BEGIN [A-Z ]*PRIVATE KEY-----/i;

export function privateInput(text: string): boolean {
  return labelled.test(text) || code.test(text) || card.test(text) || token.test(text);
}
