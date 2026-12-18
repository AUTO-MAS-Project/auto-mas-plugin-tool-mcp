import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import { runInNewContext } from 'node:vm'
import { h, ref } from 'vue'

const base = new URL('../../src/auto_mas_mcp/', import.meta.url)
const js = await readFile(new URL('ui/main.js', base), 'utf8')

test('the saved configuration drives status and copy uses the reported port', async () => {
  let mount, dispose, reload, clipboard
  const pending = []
  const context = {
    navigator: { clipboard: { writeText: text => { clipboard = text } } },
    __AUTO_MAS_HOST__: {
      vue: {
        h, ref, defineComponent: component => component,
        onMounted: cb => { mount = cb }, onUnmounted: cb => { dispose = cb },
      },
      blocks: { DeclarativeGroup: {} },
      antd: { Alert: {}, Button: {} },
      host: { usePanel: panel => panel },
    },
  }
  runInNewContext(js, context)
  const panel = {
    t: (key, params) => key + (params?.count ?? ''),
    notify: () => {},
    onConfigReloaded: cb => { reload = cb; return () => { reload = undefined } },
    requestLocal: (method, path) => {
      assert.equal(method, 'GET')
      assert.equal(path, '/status')
      return new Promise(resolve => pending.push(resolve))
    },
  }
  const render = context.__AUTO_MAS_PLUGIN_MODULE__.setup({ panel })
  const message = () => render().children.at(-1).children.message()
  const url = 'http://127.0.0.1:36164/api/plugin/mcp/http'
  const first = mount()
  const second = reload()
  pending[1]({ ok: true, data: { state: 'read', count: 14, url } })
  await second
  pending[0]({ ok: true, data: { state: 'off', url } })
  await first
  assert.equal(message(), 'panel.read14')
  const [copy, check] = render().children[2].children[2].children
  await copy.props.onClick()
  assert.equal(clipboard, url)
  const refresh = check.props.onClick()
  pending[2]({ ok: false, status: 403 })
  await refresh
  assert.equal(message(), 'panel.local')
  dispose()
  assert.equal(reload, undefined)
})

test('all supported locales have matching translation keys', async () => {
  const keys = await Promise.all(['zh_CN', 'en', 'ja'].map(async locale => {
    const file = new URL('i18n/' + locale + '.json', base)
    return Object.keys(JSON.parse(await readFile(file, 'utf8'))).sort()
  }))
  assert.deepEqual(keys[0], keys[1])
  assert.deepEqual(keys[0], keys[2])
})
