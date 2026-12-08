// 从后端的 /openapi.json 生成前端类型（唯一事实来源是 Pydantic 模型）。
// 不依赖后端在跑：直接 import 应用工厂，把 openapi() 写成临时 JSON 再交给 openapi-typescript。
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'

const frontend = path.resolve(import.meta.dirname, '..')
const projectRoot = path.resolve(frontend, '..')
const py = process.env.CAIGOU_PY || path.join(projectRoot, 'runtime', 'python.exe')
const python = existsSync(py) ? py : 'python'

const tmp = mkdtempSync(path.join(tmpdir(), 'caigou_openapi_'))
const jsonPath = path.join(tmp, 'openapi.json')
const pyCode = [
  'import json',
  'from pathlib import Path',
  'from backend.app import create_app',
  'from backend.config import LocalConfig',
  "app = create_app(LocalConfig(contract_sources=(), machine_name='types', port=8899, path=Path('x')), mount_static=False)",
  "Path(r'''" + jsonPath + "''').write_text(json.dumps(app.openapi(), ensure_ascii=False), encoding='utf-8')",
].join('\n')

try {
  execFileSync(python, ['-c', pyCode], { cwd: projectRoot, stdio: 'inherit' })
  mkdirSync(path.join(frontend, 'src', 'types'), { recursive: true })
  const cli = path.join(frontend, 'node_modules', 'openapi-typescript', 'bin', 'cli.js')
  execFileSync(process.execPath, [cli, jsonPath, '-o', path.join(frontend, 'src', 'types', 'api.d.ts')],
    { stdio: 'inherit' })
  console.log('类型已生成：frontend/src/types/api.d.ts')
} finally {
  rmSync(tmp, { recursive: true, force: true })
}
