import { reactive } from 'vue'
import { sendDeployPreviewRequest, type DeployPreview } from '@/junk/admin/deployPreviewRequest'
import { sendDeployRequest } from '@/junk/admin/deployRequest'

type DeployStatus = 'loading' | 'ready' | 'sending' | 'started'

export const deployPopupState = reactive({
    visible: false,
    status: 'loading' as DeployStatus,
    preview: undefined as DeployPreview | undefined,
    selected: [] as string[],
    error: '',
})

// Ignores the answer of a preview request that a newer opening has replaced.
let latestPreviewRequest = 0

export async function showDeployPopup() {
    deployPopupState.visible = true
    // A deploy still being sent keeps its state, so reopening cannot send it twice.
    if (deployPopupState.status === 'sending') return

    const request = ++latestPreviewRequest
    deployPopupState.status = 'loading'
    deployPopupState.preview = undefined
    deployPopupState.selected = []
    deployPopupState.error = ''

    const res = await sendDeployPreviewRequest()
    if (request !== latestPreviewRequest) return

    deployPopupState.status = 'ready'
    if (!res.success || !res.data) {
        deployPopupState.error = `Could not load the deploy preview: ${res.error ?? 'unknown error'}`
        return
    }
    deployPopupState.preview = res.data
    deployPopupState.selected = res.data.migrations.filter((m) => !m.applied_at).map((m) => m.name)
}

export async function startDeploy() {
    const { preview, selected, status } = deployPopupState
    if (status !== 'ready' || !preview) return
    deployPopupState.status = 'sending'
    deployPopupState.error = ''

    // Sent in the order of the list (sorted by name), not in the order of clicking.
    const names = preview.migrations.map((m) => m.name).filter((name) => selected.includes(name))
    const res = await sendDeployRequest(names)

    if (!res.success) {
        deployPopupState.status = 'ready'
        deployPopupState.error = `Could not deploy: ${res.error ?? 'unknown error'}`
        return
    }
    deployPopupState.status = 'started'
}

export function closeDeployPopup() {
    deployPopupState.visible = false
}
