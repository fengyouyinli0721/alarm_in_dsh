import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const reminderScript = path.join(here, 'reminder.py');
const pythonCandidates = ['pythonw.exe', 'pythonw', 'python.exe', 'python'];

function plainText(content) {
  if (!Array.isArray(content)) return '';
  return content
    .filter((block) => block?.type === 'text' && typeof block.text === 'string')
    .map((block) => block.text)
    .join('\n')
    .trim();
}

function isSubagent(session) {
  return Boolean(
    session?.meta?.parentSession ||
    session?.header?.parentSession ||
    session?.origin?.kind === 'subagent'
  );
}

function launchPopup({ title, message, failed, duration, silent, logger }) {
  if (!existsSync(reminderScript)) {
    logger?.warn?.(`[alarm-in-dsh] reminder.py not found: ${reminderScript}`);
    return;
  }

  const args = [reminderScript, '--complete', '--title', title, '--message', message,
    '--duration', String(duration)];
  if (failed) args.push('--failed');
  if (silent) args.push('--silent');

  // Detached pythonw keeps DSH's completion path non-blocking.
  const child = spawn(pythonCandidates[0], args, {
    cwd: here,
    detached: true,
    windowsHide: true,
    stdio: 'ignore',
  });
  child.on('error', (error) => {
    logger?.warn?.(`[alarm-in-dsh] could not start pythonw: ${String(error)}`);
  });
  child.unref();
}

export function apply(ctx, config = {}) {
  const logger = ctx.logger;
  const turnUsers = new Map();
  const disposers = [];
  const enabled = config.enabled !== false;
  const duration = Number.isFinite(config.duration) ? Math.max(0, config.duration) : 2.5;
  const silent = config.silent === true;
  const includeSubagents = config.includeSubagents === true;

  if (!enabled || typeof ctx.on !== 'function') return;

  const off = ctx.on('session/event', (session, event) => {
    try {
      if (!session || !event || typeof event.type !== 'string') return;
      const sessionId = String(session.id || '');
      if (!sessionId) return;

      if (event.type === 'turn/start') {
        if (!includeSubagents && isSubagent(session)) return;
        turnUsers.set(sessionId, []);
        return;
      }

      if (event.type === 'user/message') {
        const text = plainText(event.data?.content);
        if (!text) return;
        const bucket = turnUsers.get(sessionId);
        if (bucket) bucket.push(text);
        return;
      }

      if (event.type !== 'turn/end') return;
      const userTexts = turnUsers.get(sessionId) || [];
      turnUsers.delete(sessionId);
      if (!includeSubagents && isSubagent(session)) return;
      if (userTexts.length === 0) return;

      const reason = event.data?.reason?.kind || 'completed';
      const failed = !['completed', 'max-tokens'].includes(reason);
      const userText = userTexts.join('\n').replace(/\s+/g, ' ').trim();
      const preview = userText.length > 64 ? `${userText.slice(0, 64)}…` : userText;
      launchPopup({
        title: failed ? 'AI 任务结束（需检查）' : 'AI 任务完成',
        message: failed ? `本轮已结束：${preview}\n请检查对话中的错误信息。` : `本轮已完成：${preview}`,
        failed,
        duration,
        silent,
        logger,
      });
    } catch (error) {
      logger?.warn?.(`[alarm-in-dsh] session event handler failed: ${String(error)}`);
    }
  });
  if (typeof off === 'function') disposers.push(off);

  const cleanup = () => {
    for (const dispose of disposers.splice(0)) dispose();
    turnUsers.clear();
  };
  ctx.on?.('dispose', cleanup);
  return cleanup;
}
