#!/usr/bin/env node

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

function resolvePython() {
  for (const entry of [['py', '-3'], ['python'], ['python3']]) {
    const result = spawnSync(entry[0], [...entry.slice(1), '--version'], { encoding: 'utf8', windowsHide: true });
    if ((result.status ?? 1) === 0) return entry;
  }
  throw new Error('未找到可用的 Python 解释器');
}

const here = path.dirname(fileURLToPath(import.meta.url));
const script = path.join(here, 'commit_message_from_csv.py');
const [bin, ...prefix] = resolvePython();
const result = spawnSync(bin, [...prefix, '-X', 'utf8', script, ...process.argv.slice(2)], { stdio: 'inherit', windowsHide: true });
process.exit(result.status ?? 1);
