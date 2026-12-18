import { defineComponent, h, onMounted, onUnmounted, ref, type PropType } from 'vue'
import { Alert, Button } from 'ant-design-vue'
import { host, type PluginPanelContext } from '@auto-mas/host'
import { DeclarativeGroup } from '@auto-mas/blocks'

interface Status {
  state: 'off' | 'read' | 'write' | 'failed' | 'local' | 'checking'
  url?: string
  count?: number
}

export default defineComponent({
  name: 'McpService',
  props: { panel: { type: Object as PropType<PluginPanelContext>, required: true } },
  setup(props) {
    const panel = host.usePanel(props.panel)
    const t = (key: string, params?: Record<string, unknown>) => panel.t('panel.' + key, params)
    const status = ref<Status>({ state: 'checking' })
    let sequence = 0
    async function check() {
      const id = ++sequence
      status.value = { state: 'checking', url: status.value.url }
      try {
        const response = await panel.requestLocal?.<Status>('GET', '/status')
        if (id !== sequence) return
        if (response?.ok) status.value = response.data
        else status.value = { state: !response || response.status === 403 ? 'local' : 'failed' }
      } catch {
        if (id === sequence) status.value = { state: 'failed' }
      }
    }
    async function copy() {
      if (!status.value.url) return
      try {
        await navigator.clipboard.writeText(status.value.url)
        panel.notify('success', t('copied'))
      } catch {
        panel.notify('warning', t('manualCopy'))
      }
    }
    onMounted(check)
    const unsubscribe = panel.onConfigReloaded(check)
    onUnmounted(() => {
      sequence++
      unsubscribe()
    })

    return () => {
      const { state, url, count } = status.value
      const ready = state === 'read' || state === 'write'
      const type = ready ? 'success' : state === 'failed' ? 'error' : state === 'local' ? 'warning' : 'info'
      return h('div', { class: 'mcp-tool' }, [
        h(DeclarativeGroup, { panel, groups: ['service'] }),
        h('div', { class: 'mcp-note' }, t('note')),
        h('div', { class: 'mcp-toolbar' }, [
          h('span', { class: 'mcp-label' }, t('address')),
          h('code', { class: 'mcp-url' }, url || '—'),
          h('div', { class: 'mcp-actions' }, [
            h(Button, { disabled: !url, onClick: copy }, () => t('copy')),
            h(Button, { loading: state === 'checking', onClick: check }, () => t('check')),
          ]),
        ]),
        h(Alert, { type, showIcon: true, role: 'status' }, {
          message: () => t(state, { count }),
          ...(ready ? { description: () => t('connect') } : {}),
        }),
      ])
    }
  },
})
