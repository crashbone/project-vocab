import { onBeforeUnmount, onMounted } from 'vue'
import { useAppStore } from '@/stores/appStore'
import { decryptPracticeSession, fetchPracticeSessions, type RawPracticeSessionJSON } from '@/wordManagement/fetchPracticeSessions'
import { createDecryptor } from '@/junk/crypto/userCrypto'
import { toPracticeSession } from '@/junk/util/practiceStats'

const RECONNECT_DELAY_MS = 5000
// Same values as main/src/backend/api/ws_practiceSession.py.
const MESSAGE_HIDDEN = '0'
const MESSAGE_VISIBLE = '1'
const CLOSE_UNAUTHORIZED = 1008
// After leaving, the server needs a moment to write the last seconds.
const RELOAD_AFTER_LEAVE_MS = 1000

/**
 * Keeps a websocket open while a practice page is mounted. The server measures the time itself;
 * the client only reports whether the tab is visible. Saved sessions come back and reorder the dashboard.
 */
export function usePracticeSession(pageId: () => string | undefined) {
    const appStore = useAppStore()
    let socket: WebSocket | undefined
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined
    let active = false

    const applySession = async (raw: RawPracticeSessionJSON) => {
        const session = await decryptPracticeSession(await createDecryptor(), raw)
        // Also re-sorts the groups.
        appStore.dashboardModel?.upsertPracticeSession(toPracticeSession(session))
    }

    const connect = () => {
        clearTimeout(reconnectTimer)
        const id = pageId()
        // A hidden tab connects once it becomes visible again.
        if (!active || !id || socket || document.hidden) return

        const ws = new WebSocket(`wss://${window.location.host}/api/ws/practice/${id}`)
        socket = ws
        ws.onopen = () => { if (document.hidden) ws.send(MESSAGE_HIDDEN) }
        ws.onmessage = (event) => {
            applySession(JSON.parse(event.data).session)
                .catch(err => console.error('Failed to read practice session:', err))
        }
        ws.onclose = (event) => {
            if (socket !== ws) return
            socket = undefined
            if (active && event.code !== CLOSE_UNAUTHORIZED) reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
        }
    }

    const onVisibilityChange = () => {
        if (!socket) {
            connect()
            return
        }
        if (socket.readyState === WebSocket.OPEN) socket.send(document.hidden ? MESSAGE_HIDDEN : MESSAGE_VISIBLE)
    }

    onMounted(() => {
        active = true
        document.addEventListener('visibilitychange', onVisibilityChange)
        connect()
    })

    onBeforeUnmount(() => {
        active = false
        clearTimeout(reconnectTimer)
        document.removeEventListener('visibilitychange', onVisibilityChange)
        socket?.close()
        socket = undefined
        // The final save cannot be sent over the closed socket.
        setTimeout(async () => {
            const sessions = await fetchPracticeSessions()
            if (sessions.length > 0) appStore.dashboardModel?.setPracticeSessions(sessions.map(toPracticeSession))
        }, RELOAD_AFTER_LEAVE_MS)
    })
}
