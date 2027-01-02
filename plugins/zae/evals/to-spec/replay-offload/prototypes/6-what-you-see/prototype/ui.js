// PROTOTYPE, throwaway. Issue 6: what you see during an offload, and how you leave it.
// Pure: view(cfg, keys, t) -> { lines: [{to, s}], live: [s], exit: null | number }. No terminal, no page in here.
const UI = (() => {
  const C = (n) => (s) => `\x1b[${n}m${s}\x1b[0m`;
  const dim = C(2), red = C(31), green = C(32), yellow = C(33), blue = C(34), bold = C(1);
  const clock = (s) => { s = Math.max(0, Math.round(s)); const m = Math.floor(s / 60); return m ? `${m}m${String(s % 60).padStart(2, '0')}s` : `${s}s`; };
  const clip = (s, n) => (s.length > n ? s.slice(0, n - 1) + '…' : s);
  const ID = 'a7k2', LOGS = `~/.cache/gh-offload/${ID}`;

  // --- made-up offloads ---------------------------------------------------
  const names = ['empty_input', 'large_page', 'retry_once', 'expired_token', 'two_writers', 'unicode_key', 'rollback', 'slow_reader', 'sorted_keys', 'bad_header'];
  function tests(item, n, start, secs, fail) {
    const out = [[start + 2, `collected ${n} items`]];
    for (let i = 0; i < n; i++) {
      const bad = fail && i === Math.floor(n * 0.6);
      out.push([start + 4 + ((secs - 8) * i) / n, `tests/${item}/test_${'abcdef'[i % 6]}.py::test_${names[(i * 7) % 10]} ${bad ? 'FAILED' : 'PASSED'} [${String(Math.round((100 * (i + 1)) / n)).padStart(3)}%]`]);
    }
    const e = start + secs - 2;
    if (fail) out.push([e, '=========== FAILURES ==========='], [e, '    def test_two_writers(conn):'], [e, '>       assert conn.count("orders") == 2'], [e, 'E       assert 1 == 2'],
      [e, `FAILED tests/${item}/test_c.py::test_two_writers - assert 1 == 2`], [e, `====== 1 failed, ${n - 1} passed in ${clock(secs - 4)} ======`]);
    else out.push([e, `====== ${n} passed in ${clock(secs - 4)} ======`]);
    return out;
  }
  const piece = (item, start, secs, code = 0, n = 40) => ({ item, start, end: start + secs, code, out: tests(item, n, start, secs, code) });
  function many() {
    const ps = [];
    for (let i = 0; i < 60; i++) {
      const start = 35 + Math.floor(i / 24) * 130 + (i % 24) * 2, secs = 95 + ((i * 37) % 60), bad = i === 17 || i === 41;
      ps.push({ item: `module_${String(i + 1).padStart(2, '0')}`, start, end: start + secs, code: bad ? 1 : 0,
        out: Array.from({ length: 20 }, (_, k) => [start + 3 + (k * (secs - 6)) / 20, k === 19 ? (bad ? '2 mutants survived' : 'no mutant survived') : `mutant ${k + 1} of 19 killed`]) });
    }
    return ps;
  }
  const SCENARIOS = {
    one: { title: 'One command', cmd: 'pytest tests/unit', pieces: () => [piece('unit', 35, 150)] },
    four: { title: 'Four groups, one fails', cmd: 'pytest tests/{}', pieces: () => [piece('unit', 35, 90), piece('api', 36, 160), piece('db', 52, 110, 1), piece('browser', 77, 170)] },
    sixty: { title: '60 items, two fail', cmd: 'mutate {}', pieces: many },
    lost: { title: 'A piece is lost', cmd: 'pytest tests/{}', pieces: () => { const l = piece('db', 52, 90); l.lost = true; l.out = l.out.slice(0, 20); return [piece('unit', 35, 90), piece('api', 36, 130), l]; } },
    refused: { title: 'Refused before the push', cmd: 'pytest tests/unit', refuse: 'config/dev.env looks like it holds a secret (line 4)' },
  };

  // --- keys: how you leave ------------------------------------------------
  // cfg.leave: 'cancel' = Ctrl-C cancels, d leaves it running; 'ask' = Ctrl-C asks; 'keep' = Ctrl-C leaves it running
  function leaving(cfg, keys, t) {
    const s = { cancel: null, left: null, asking: false };
    for (const k of keys) {
      if (k.t > t || s.left !== null) break;
      if (k.key === 'kill') { s.left = k.t; s.killed = true; continue; }
      const mode = cfg.who === 'agent' ? 'cancel' : cfg.leave;
      if (s.cancel !== null) { if (k.key === '^C') s.left = k.t; continue; }
      if (k.key === '^C') {
        if (mode === 'cancel' || s.asking) { s.cancel = k.t; s.asking = false; } else if (mode === 'ask') s.asking = true; else s.left = k.t;
      } else if (s.asking) { if (k.key === 'c') s.cancel = k.t; if (k.key === 'd') s.left = k.t; s.asking = false; }
      else if (k.key === 'd' && mode === 'cancel' && cfg.who !== 'agent') s.left = k.t;
    }
    return s;
  }

  function view(cfg, keys, t) {
    const sc = SCENARIOS[cfg.scenario], lines = [], live = [];
    const own = (at, s) => lines.push({ at, to: 'err', s }), cmd = (at, s) => lines.push({ at, to: 'out', s });
    if (sc.refuse) {
      own(0, red(`offload: refused, nothing was sent: ${sc.refuse}`)); own(0, '  Ignore the file in git, or send it with --allow config/dev.env');
      return { lines, live, exit: 125 };
    }
    const q = leaving(cfg, keys, t), tty = cfg.who !== 'agent';
    const ps = sc.pieces().map((p) => {
      if (q.cancel === null || p.end <= q.cancel) return p;
      const ran = p.start <= q.cancel, end = ran ? q.cancel + 12 : q.cancel + 2;
      return { ...p, cancelled: true, end, out: ran ? p.out.filter(([a]) => a < end) : [] };
    });
    const W = Math.max(...ps.map((p) => p.item.length)), single = ps.length === 1;
    const now = q.left !== null ? Math.min(t, q.left) : t;
    // a line is shown when its output window has ended: every 10 s, and some seconds to fetch it
    const seen = (p, a) => Math.min(p.end + 1, p.start + Math.ceil((a - p.start + 0.01) / 10) * 10 + 4);
    const state = (p) => (now >= p.end ? (p.cancelled ? 'cancelled' : p.lost ? 'lost' : p.code ? 'failed' : 'passed') : now >= p.start ? 'running' : 'waiting');
    const mark = { passed: green('✓'), failed: red('✗'), lost: yellow('!'), cancelled: dim('–'), running: blue('●'), waiting: dim('○') };
    const layout = single ? 'single' : tty ? cfg.layout : 'quiet';

    own(0, `offload ${bold(ID)}: ${sc.cmd}${single ? '' : `, ${ps.length} pieces`}, on fargate-spot`);
    own(0, dim('  sent 214 files, 3 of them untracked'));
    own(3, dim('  https://github.com/zeroae/example/actions/runs/1234567'));
    if (!tty) own(3, `  if this command is stopped, the offload goes on: gh offload watch ${ID}`);

    for (const p of ps) {
      const tag = p.item.padEnd(W), took = clock(p.end - p.start), tail = p.out.slice(-8);
      if (single) { own(p.start, dim(`  started after ${clock(p.start)}`)); for (const [a, s] of p.out) cmd(seen(p, a), s); }
      if (layout === 'stream') for (const [a, s] of p.out) cmd(seen(p, a), `${C(31 + (1 + ps.indexOf(p)) % 6)(tag)} │ ${s}`);
      if (layout === 'quiet' && ps.length <= 10) own(p.start, p.cancelled && !p.out.length ? null : `● ${tag}  started`);
      if (single || p.cancelled) continue;
      if (p.lost) own(p.end, `${mark.lost} ${tag}  lost after ${took}: AWS took the machine back`);
      else if (p.code) {
        own(p.end + 1, `${mark.failed} ${tag}  failed, exit ${p.code}, ${took}`);
        if (layout !== 'stream') { for (const [, s] of tail) cmd(p.end + 1, `  ${dim('│')} ${s}`); own(p.end + 1, dim(`  full log: ${LOGS}/${p.item}.log`)); }
      } else if (layout !== 'table' && ps.length <= 10) own(p.end + 1, `${mark.passed} ${tag}  passed, ${took}`);
    }
    // many pieces in a pipe: one line a minute instead of one for each start and end
    if (layout === 'quiet' && ps.length > 10) for (let m = 60; m < Math.max(...ps.map((p) => p.end)); m += 60) {
      const n = (f) => ps.filter(f).length;
      own(m, `  ${clock(m)}: ${n((p) => p.end <= m)} of ${ps.length} done, ${n((p) => p.start <= m && p.end > m)} running, ${n((p) => p.start > m)} waiting`);
    }

    // --- the end ---
    const end = Math.max(...ps.map((p) => p.end)) + 3; let exit = null;
    const failed = ps.filter((p) => p.code && !p.cancelled), lost = ps.filter((p) => p.lost && !p.cancelled), stopped = ps.filter((p) => p.cancelled);
    if (q.cancel !== null) own(q.cancel, yellow(`cancelling ${ID} … ${tty ? dim('(Ctrl-C again: don\'t wait for it)') : ''}`));
    if (q.left !== null && t >= q.left) {
      exit = q.cancel !== null ? 130 : q.killed ? 143 : 125; // never 0: `offload && deploy` must not go on without a result
      if (q.killed) { /* nobody is left to print */ }
      else if (q.cancel !== null) own(q.left, `offload ${ID}: cancel requested, not confirmed`);
      else { own(q.left, `offload ${ID} goes on without you`); own(q.left, `  come back: gh offload watch ${ID}`); own(q.left, `  stop it:   gh offload cancel ${ID}`); }
    } else if (now >= end) {
      const good = ps.length - failed.length - lost.length - stopped.length;
      const say = [failed.length && red(`${failed.length} failed`), lost.length && yellow(`${lost.length} lost`), stopped.length && `${stopped.length} cancelled`, good && green(`${good} passed`)].filter(Boolean).join(', ');
      exit = stopped.length ? 130 : failed.length ? failed[0].code : lost.length ? 125 : 0;
      own(end, single ? `offload ${ID}: ${stopped.length ? 'cancelled' : 'exit 0'} after ${clock(end)}` : `offload ${ID}: ${say}, ${clock(end)}`);
      for (const p of ps.length > 1 ? [...failed, ...lost] : []) own(end, `  ${p.lost ? mark.lost : mark.failed} ${p.item}  ${p.lost ? 'lost' : `exit ${p.code}`}`);
      if (!single && !stopped.length) own(end, dim(`  logs of all pieces: ${LOGS}/`));
      if (failed.length + lost.length && !stopped.length) own(end, dim(`  run only these again: gh offload retry ${ID}`));
    }
    const shown = lines.filter((l) => l.s && l.at <= now).map((l, i) => [l, i]).sort((a, b) => a[0].at - b[0].at || a[1] - b[1]).map(([l]) => l);

    // --- the part that is redrawn in place, only on a terminal ---
    if (tty && exit === null) {
      const n = (s) => ps.filter((p) => state(p) === s).length;
      if (layout === 'table') {
        const rows = ps.length <= 12 ? ps : ps.filter((p) => state(p) === 'running').slice(0, 12);
        live.push('');
        for (const p of rows) {
          const st = state(p), last = p.out.filter(([a]) => seen(p, a) <= now).pop();
          live.push(`${mark[st]} ${p.item.padEnd(W)}  ${(st === 'waiting' ? '' : clock(Math.min(now, p.end) - p.start)).padStart(6)}  ${dim(clip(st === 'running' ? (last ? last[1] : 'started') : st, 62))}`);
        }
        if (ps.length > 12 && n('running') > rows.length) live.push(dim(`  … and ${n('running') - rows.length} more running`));
      }
      const count = single ? state(ps[0]) : ['passed', 'failed', 'lost', 'running', 'waiting'].filter(n).map((s) => `${n(s)} ${s}`).join(' · ');
      const hint = q.asking ? '' : q.cancel !== null ? 'cancelling' : { cancel: 'Ctrl-C cancels · d leaves it running', ask: 'Ctrl-C to leave', keep: 'Ctrl-C leaves it running' }[cfg.leave];
      if (layout !== 'quiet' || q.asking) live.push(dim(`── ${clock(now)} · ${count} ── ${hint}`));
      if (q.asking) live.push(bold('Leave?  c cancel it · d leave it running · Enter keep following'));
    }
    return { lines: shown, live, exit };
  }

  const OTHER = `$ gh offload list
ID    STARTED     STATE               COMMAND
a7k2  4 min ago   running  31/60      mutate {}
p0x9  25 min ago  failed   1 of 4     pytest tests/{}
c3m1  1 h ago     passed              pytest tests/unit

$ gh offload list --all        ${dim('# also those of other people, with a column for who')}

$ gh offload watch             ${dim('# the newest one that you started from this repo')}
$ gh offload watch p0x9        ${dim('# one that ended: same last lines and exit code again')}
${red('✗')} db  failed, exit 1, 1m50s
  ${dim('│')} E       assert 1 == 2
offload p0x9: ${red('1 failed')}, ${green('3 passed')}, 4m10s
$ echo $?
1
$ gh offload watch a7k2 module_18   ${dim('# one piece: its whole output, live')}

$ gh offload cancel a7k2
offload a7k2: cancelled, 31 pieces had passed
$ gh offload cancel            ${dim('# no id: refuses, and prints the list')}

$ gh offload --detach -- pytest tests/unit
a7k2                           ${dim('# only the id on stdout')}`;
  return { view, SCENARIOS, OTHER };
})();
if (typeof module !== 'undefined') module.exports = UI;
