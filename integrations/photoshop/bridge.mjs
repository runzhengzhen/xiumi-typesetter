#!/usr/bin/env node
// Original adapter for the separately installed MIT Photoshop MCP package.
// This is its macOS executor channel, not an MCP server connection.
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const usage = 'node bridge.mjs doctor|run --package-dir <installation> --app-name <name> --app-path <app.app> [--jsx <file.jsx>]';
try {
  const [command, ...tokens] = process.argv.slice(2);
  if (!['doctor', 'run'].includes(command)) throw new Error(usage);
  const options = {};
  const allowed = new Set(['--package-dir', '--app-name', '--app-path', '--jsx']);
  for (let i = 0; i < tokens.length; i += 2) {
    if (!allowed.has(tokens[i]) || !tokens[i + 1] || tokens[i + 1].startsWith('--') || options[tokens[i]]) throw new Error(usage);
    options[tokens[i]] = tokens[i + 1];
  }
  for (const key of ['--package-dir', '--app-name', '--app-path']) if (!options[key]) throw new Error(usage);
  if (process.platform !== 'darwin') throw new Error('This executor bridge is macOS only; use upstream MCP for other supported platforms.');
  const moduleRoot = path.resolve(options['--package-dir'], 'node_modules/@alisaitteke/photoshop-mcp');
  const metadata = JSON.parse(await readFile(path.join(moduleRoot, 'package.json'), 'utf8'));
  if (metadata.version !== '1.7.38') throw new Error('Executor adapter validated with 1.7.38 only. Verify package interface before adapting another version.');
  const { MacOSExecutor } = await import(pathToFileURL(path.join(moduleRoot, 'dist/platform/macos-executor.js')));
  const executor = new MacOSExecutor();
  executor.setAppName(options['--app-name']);
  executor.setAppPath(path.resolve(options['--app-path']));
  let script;
  if (command === 'doctor') {
    // No document titles, paths or artwork returned by this connection check.
    script = '(function(){return "Photoshop version="+app.version+"; open_documents="+app.documents.length;})();';
  } else {
    if (!options['--jsx'] || path.extname(options['--jsx']).toLowerCase() !== '.jsx') throw new Error('run requires an explicit --jsx file.');
    script = await readFile(path.resolve(options['--jsx']), 'utf8');
    if (Buffer.byteLength(script) > 2 * 1024 * 1024) throw new Error('JSX exceeds 2 MiB.');
  }
  const result = await executor.execute(script, 180000);
  console.log(JSON.stringify({ channel: 'package-macos-executor', package_version: metadata.version, result }, null, 2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
