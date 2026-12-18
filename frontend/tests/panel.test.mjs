import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import vm from 'node:vm'
import * as vue from 'vue'

const js = await readFile(new URL('../../src/my_plugin/ui/main.js', import.meta.url), 'utf8')
const blank = () => null
const host = { vue, ui: { SectionCard: blank, SwitchTile: blank }, antd: {
  Button: blank, FormItem: blank, Input: blank,
} }

function mount(t, saveConfig) {
  const sandbox = { __AUTO_MAS_HOST__: host }
  vm.runInNewContext(js, sandbox)
  const panel = {
    locked: vue.ref(false),
    busy: vue.ref(false),
    configRevision: vue.ref(1),
    values: vue.ref({ general: { enabled: true, project_label: 'Initial' } }),
    t: key => key,
    saveConfig,
  }
  const scope = vue.effectScope()
  t.after(() => scope.stop())
  const render = scope.run(() => sandbox.__AUTO_MAS_PLUGIN_MODULE__.setup({ panel }))
  const card = () => render().children[0]
  return {
    panel,
    button: () => card().children.actions(),
    input: () => card().children.default()[1].children.default(),
    toggle: () => card().children.default()[0],
    status: () => card().children.default()[2]?.children,
  }
}

test('typing keeps a local draft and commits only changed fields once', async t => {
  const calls = []
  const page = mount(t, async (changes, phase) => {
    calls.push([changes, phase])
    return { ok: true }
  })
  page.input().props['onUpdate:value']('One')
  page.input().props['onUpdate:value']('One two')
  assert.equal(page.input().props.value, 'One two')
  assert.equal(calls.length, 0)
  await page.button().props.onClick()
  assert.deepEqual(JSON.parse(JSON.stringify(calls)), [[
    [{ group: 'general', field: 'project_label', value: 'One two' }], 'commit',
  ]])
  assert.equal(page.button().props.disabled, true)
})

test('failed save keeps edits; host refresh resets stale edits', async t => {
  let commits = 0
  const page = mount(t, async () => {
    commits++
    return { ok: false }
  })
  page.toggle().props.onChange(false)
  await page.button().props.onClick()
  assert.equal(page.toggle().props.checked, false)
  assert.equal(page.button().props.disabled, false)
  page.panel.values.value = { general: { enabled: true, project_label: 'Reloaded' } }
  page.panel.configRevision.value++
  await vue.nextTick()
  assert.equal(page.toggle().props.checked, true)
  assert.equal(page.input().props.value, 'Reloaded')
  await page.button().props.onClick()
  assert.equal(commits, 1)
})

test('failed save remains retryable after the host echoes its in-memory draft', async t => {
  let commits = 0
  const page = mount(t, async (changes, phase) => {
    if (phase === 'commit') commits++
    page.panel.values.value.general.project_label = changes[0].value
    await vue.nextTick()
    return { ok: phase === 'draft' || commits > 1 }
  })
  page.input().props['onUpdate:value']('Retry me')
  await page.button().props.onClick()
  assert.equal(page.input().props.value, 'Retry me')
  assert.equal(page.button().props.disabled, false)
  await page.button().props.onClick()
  assert.equal(commits, 2)
  assert.equal(page.button().props.disabled, true)
})

test('reverting a failed edit cannot save it through the host leave dialog', async t => {
  const submitted = []
  const page = mount(t, async (changes, phase) => {
    submitted.push([phase, JSON.parse(JSON.stringify(changes))])
    for (const change of changes) {
      page.panel.values.value[change.group][change.field] = change.value
    }
    await vue.nextTick()
    return phase === 'commit' ? { ok: false } : { ok: true }
  })
  // Another host field already has an independent unsaved edit.
  page.panel.values.value.general.enabled = false
  await vue.nextTick()

  page.input().props['onUpdate:value']('Do not keep')
  await page.button().props.onClick()
  assert.equal(page.input().props.value, 'Do not keep')
  assert.equal(page.button().props.disabled, false)
  page.input().props['onUpdate:value']('Initial')
  assert.equal(page.button().props.disabled, true)
  assert.deepEqual(submitted, [
    ['commit', [{ group: 'general', field: 'project_label', value: 'Do not keep' }]],
    ['draft', [{ group: 'general', field: 'project_label', value: 'Initial' }]],
  ])
  // Save-and-leave computes its patch from the host draft, not the plugin's input.
  const baseline = { enabled: true, project_label: 'Initial' }
  const leavePatch = Object.fromEntries(Object.entries(page.panel.values.value.general)
    .filter(([field, value]) => value !== baseline[field]))
  assert.deepEqual(leavePatch, { enabled: false })
})

test('failed save does not restore over a newer host value', async t => {
  const phases = []
  const page = mount(t, async (_changes, phase) => {
    phases.push(phase)
    page.panel.values.value.general.project_label = 'Newer host value'
    await vue.nextTick()
    return { ok: false }
  })
  page.input().props['onUpdate:value']('Candidate')
  await page.button().props.onClick()
  assert.deepEqual(phases, ['commit'])
  assert.equal(page.panel.values.value.general.project_label, 'Newer host value')
  assert.equal(page.button().props.disabled, false)
})

test('rejected draft cleanup warns not to save when leaving', async t => {
  const page = mount(t, async (changes, phase) => {
    if (phase === 'commit') {
      page.panel.values.value.general.project_label = changes[0].value
      await vue.nextTick()
    }
    return { ok: false }
  })
  page.input().props['onUpdate:value']('Candidate')
  await page.button().props.onClick()
  assert.equal(page.status(), 'plugins.my_plugin.ui.discardOnLeave')
})
