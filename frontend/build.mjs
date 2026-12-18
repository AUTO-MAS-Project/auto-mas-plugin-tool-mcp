/**
 * 将 TypeScript/Vue 原生 v2 面板入口打包到 `src/auto_mas_mcp/ui/main.js` 与 `main.css`。
 *
 * 关键合规约束（UI-S02）：
 * - 输出为 IIFE，把组件导出到 `globalThis.__AUTO_MAS_PLUGIN_MODULE__`；
 * - 将 `vue` / `ant-design-vue` / `@auto-mas/*` 外部化并映射到 `globalThis.__AUTO_MAS_HOST__`，
 *   禁止把 Vue 或 Ant Design Vue 二次打进插件产物。
 */

import { copyFileSync, mkdirSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const outDir = path.resolve(__dirname, '../src/auto_mas_mcp/ui')
mkdirSync(outDir, { recursive: true })

const HOST_MODULES = {
  vue: 'globalThis.__AUTO_MAS_HOST__.vue',
  'ant-design-vue': 'globalThis.__AUTO_MAS_HOST__.antd',
  '@auto-mas/host': 'globalThis.__AUTO_MAS_HOST__',
  '@auto-mas/ui': 'globalThis.__AUTO_MAS_HOST__.ui',
  '@auto-mas/blocks': 'globalThis.__AUTO_MAS_HOST__.blocks',
  '@auto-mas/controls': 'globalThis.__AUTO_MAS_HOST__.controls',
}

const hostExternalPlugin = {
  name: 'auto-mas-host-externals',
  setup(build) {
    const filter = new RegExp(
      `^(${Object.keys(HOST_MODULES)
        .map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
        .join('|')})$`
    )
    build.onResolve({ filter }, args => ({
      path: args.path,
      namespace: 'auto-mas-host',
    }))
    build.onLoad({ filter: /.*/, namespace: 'auto-mas-host' }, args => ({
      contents: `module.exports = ${HOST_MODULES[args.path]};`,
      loader: 'js',
    }))
  },
}

async function main() {
  const { build } = await import('esbuild')
  await build({
    entryPoints: [path.resolve(__dirname, 'src/entries/main.ts')],
    outfile: path.join(outDir, 'main.js'),
    bundle: true,
    format: 'iife',
    globalName: '__AUTO_MAS_PLUGIN_MODULE__',
    footer: {
      js: 'globalThis.__AUTO_MAS_PLUGIN_MODULE__ = __AUTO_MAS_PLUGIN_MODULE__.default || __AUTO_MAS_PLUGIN_MODULE__;',
    },
    plugins: [hostExternalPlugin],
    target: 'es2022',
  })
  copyFileSync(
    path.resolve(__dirname, 'src/styles/main.css'),
    path.join(outDir, 'main.css')
  )
  console.log('Built plugin UI bundle into', outDir)
}

main().catch(err => {
  console.error(err)
  process.exit(1)
})
