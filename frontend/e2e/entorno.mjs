import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const task = process.argv[2] ?? 'test'
function run(command, args, cwd = root) { const result = spawnSync(command, args, { cwd, stdio: 'inherit', shell: false }); if (result.status !== 0) process.exit(result.status ?? 1) }
if (!fs.existsSync(path.join(root, '.env'))) throw Error('Run python scripts/init_env.py first.')
const env = Object.fromEntries(fs.readFileSync(path.join(root, '.env'), 'utf8').split(/\r?\n/).filter(line => /^[A-Z_]+=/.test(line)).map(line => { const i = line.indexOf('='); return [line.slice(0, i), line.slice(i + 1)] }))
if (!/^elegidos-[a-z0-9-]+$/.test(env.COMPOSE_PROJECT_NAME ?? '')) throw Error('Refusing to operate a different Compose project.')
if (task === 'preparar') { run('docker', ['compose', 'up', '-d', '--build', '--wait']); run('docker', ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'seed_demo']) }
else if (task === 'retirar') run('docker', ['compose', 'down', '--remove-orphans'])
else if (task === 'test') { process.env.E2E_BASE_URL ??= 'http://localhost:' + env.FRONTEND_PORT; run(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', ...process.argv.slice(3)], path.join(root, 'frontend')) }
else throw Error('Unknown command.')
