#!/usr/bin/env node
// PROTOTYPE, throwaway. Plays a made-up offload in your real terminal; starts nothing.
//   node prototype/see.js [one|four|sixty|lost|refused] [stream|table|quiet] [cancel|ask|keep] [speed]
// In a pipe (| cat) it shows what an agent gets.
const UI = require('./ui.js');
const [scenario = 'four', layout = 'table', leave = 'cancel', speed = '10'] = process.argv.slice(2);
const tty = process.stdout.isTTY, cfg = { scenario, layout, leave, who: tty ? 'person' : 'agent' };
const keys = [], t0 = Date.now(), now = () => ((Date.now() - t0) / 1000) * Number(speed);
let printed = 0, drawn = 0;
function draw() {
  const v = UI.view(cfg, keys, now());
  let s = drawn ? `\x1b[${drawn}A\x1b[J` : '';
  for (const l of v.lines.slice(printed)) { if (tty) s += l.s + '\n'; else (l.to === 'out' ? process.stdout : process.stderr).write(l.s.replace(/\x1b\[\d+m/g, '') + '\n'); }
  printed = v.lines.length; drawn = v.live.length;
  if (tty) process.stdout.write(s + v.live.map((l) => l + '\n').join(''));
  if (v.exit !== null) { if (process.stdin.isTTY) process.stdin.setRawMode(false); process.exit(v.exit); }
}
// Raw mode makes Ctrl-C a key and not a signal: a signal would kill gh at once, and give the prompt back too early.
if (process.stdin.isTTY) { process.stdin.setRawMode(true); process.stdin.on('data', (b) => { for (const c of b.toString()) keys.push({ t: now(), key: c === '\x03' ? '^C' : c }); draw(); }); }
process.on('SIGINT', () => { keys.push({ t: now(), key: '^C' }); draw(); });
setInterval(draw, 100); draw();
