#!/usr/bin/env node
/**
 * Manage a detached Vite development server that survives agent/shell cleanup.
 *
 * Root cause this solves: `npm run dev` started inside Cursor agent terminal
 * sessions is terminated when those sessions abort (status: aborted / SIGTERM).
 * This script starts Vite with detached:true + unref(), writes a PID file, and
 * refuses to spawn a second listener on the same port.
 *
 * Usage:
 *   npm run dev:start
 *   npm run dev:stop
 *   npm run dev:status
 *   npm run dev:restart
 */

import { spawn } from 'node:child_process';
import {
  existsSync,
  mkdirSync,
  openSync,
  readFileSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const STATE_DIR = path.join(ROOT, '.dev-server');
const PID_FILE = path.join(STATE_DIR, 'vite.pid');
const LOG_FILE = path.join(STATE_DIR, 'vite.log');
const HOST = '127.0.0.1';
const PORT = 5173;
const URL = `http://${HOST}:${PORT}/`;

function ensureStateDir() {
  mkdirSync(STATE_DIR, { recursive: true });
}

function readPid() {
  if (!existsSync(PID_FILE)) return null;
  const pid = Number(readFileSync(PID_FILE, 'utf8').trim());
  return Number.isInteger(pid) && pid > 0 ? pid : null;
}

function writePid(pid) {
  ensureStateDir();
  writeFileSync(PID_FILE, `${pid}\n`, 'utf8');
}

function clearPid() {
  if (existsSync(PID_FILE)) unlinkSync(PID_FILE);
}

function isProcessAlive(pid) {
  if (!pid) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

function portInUse(port = PORT, host = HOST) {
  return new Promise((resolve) => {
    const socket = net.connect({ host, port }, () => {
      socket.end();
      resolve(true);
    });
    socket.on('error', () => resolve(false));
  });
}

function httpOk(url = URL, timeoutMs = 2500) {
  return new Promise((resolve) => {
    const request = http.get(url, (response) => {
      response.resume();
      resolve(response.statusCode === 200);
    });
    request.setTimeout(timeoutMs, () => {
      request.destroy();
      resolve(false);
    });
    request.on('error', () => resolve(false));
  });
}

async function waitForReady(timeoutMs = 20000) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    if (await httpOk()) return true;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  return false;
}

async function status() {
  const pid = readPid();
  const alive = isProcessAlive(pid);
  const listening = await portInUse();
  const healthy = listening ? await httpOk() : false;

  if (pid && !alive) clearPid();

  console.log(`URL:        ${URL}`);
  console.log(`PID file:   ${pid ?? '(none)'}`);
  console.log(`Process:    ${alive ? `running (pid ${pid})` : 'not running'}`);
  console.log(`Port ${PORT}:  ${listening ? 'in use' : 'free'}`);
  console.log(`HTTP 200:   ${healthy ? 'yes' : 'no'}`);
  console.log(`Log file:   ${LOG_FILE}`);

  if (listening && !alive) {
    console.log(
      'Note: something else is listening on 5173, but this project PID file is stale or missing.',
    );
  }

  return healthy ? 0 : 1;
}

async function start() {
  ensureStateDir();
  const existingPid = readPid();

  if (isProcessAlive(existingPid) && (await httpOk())) {
    console.log(`Dev server already running (pid ${existingPid}) at ${URL}`);
    return 0;
  }

  if (existingPid && !isProcessAlive(existingPid)) clearPid();

  if (await portInUse()) {
    if (await httpOk()) {
      console.log(`Port ${PORT} already serves ${URL}; not starting a duplicate.`);
      return 0;
    }
    console.error(
      `Port ${PORT} is occupied by another process that is not serving this app. Stop it, then retry.`,
    );
    return 1;
  }

  const viteBin = path.join(ROOT, 'node_modules', '.bin', 'vite');
  if (!existsSync(viteBin)) {
    console.error('Vite is not installed. Run `npm install` in the project root first.');
    return 1;
  }

  const logFd = openSync(LOG_FILE, 'a');
  const child = spawn(
    viteBin,
    ['--host', HOST, '--port', String(PORT), '--strictPort'],
    {
      cwd: ROOT,
      detached: true,
      stdio: ['ignore', logFd, logFd],
      env: { ...process.env },
    },
  );
  child.unref();

  if (!child.pid) {
    console.error('Failed to start Vite process.');
    return 1;
  }

  writePid(child.pid);
  console.log(`Started detached Vite (pid ${child.pid}). Waiting for ${URL} ...`);

  const ready = await waitForReady();
  if (!ready) {
    console.error(`Vite did not become ready in time. Check ${LOG_FILE}`);
    return 1;
  }

  console.log(`Ready: ${URL}`);
  console.log(`Logs:  ${LOG_FILE}`);
  console.log('This process is detached from the current shell and will keep running.');
  return 0;
}

async function stop() {
  const pid = readPid();
  const listening = await portInUse();

  if (!pid && !listening) {
    console.log('Dev server is not running.');
    return 0;
  }

  if (pid && isProcessAlive(pid)) {
    try {
      process.kill(pid, 'SIGTERM');
    } catch (error) {
      console.error(`Could not signal pid ${pid}: ${error.message}`);
      return 1;
    }

    const deadline = Date.now() + 8000;
    while (Date.now() < deadline && isProcessAlive(pid)) {
      await new Promise((resolve) => setTimeout(resolve, 200));
    }

    if (isProcessAlive(pid)) {
      try {
        process.kill(pid, 'SIGKILL');
      } catch {
        // ignore
      }
    }
  }

  clearPid();

  if (await portInUse()) {
    console.error(
      `Port ${PORT} is still in use after stop. Another process may own it; inspect with: lsof -nP -iTCP:${PORT} -sTCP:LISTEN`,
    );
    return 1;
  }

  console.log('Dev server stopped.');
  return 0;
}

async function restart() {
  const stopped = await stop();
  if (stopped !== 0) return stopped;
  return start();
}

const command = process.argv[2] || 'status';
let code = 1;
if (command === 'start') code = await start();
else if (command === 'stop') code = await stop();
else if (command === 'restart') code = await restart();
else if (command === 'status') code = await status();
else {
  console.error('Usage: node scripts/dev-server.mjs <start|stop|status|restart>');
  code = 1;
}
process.exitCode = code;
