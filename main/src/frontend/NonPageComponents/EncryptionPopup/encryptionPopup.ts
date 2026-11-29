import { reactive } from 'vue'
import { useAppStore } from '@/stores/appStore'
import type { InitialDataUser } from '@/junk/fetchInitialData'
import { createKeys, unlockPrivateKey, MIN_PASSWORD_LENGTH } from '@/junk/crypto/e2e'
import { deleteKey, saveKey } from '@/junk/crypto/keyStore'
import { fetchPages } from '@/wordManagement/fetchPages'
import { loadPracticeSessions } from '@/wordManagement/fetchPracticeSessions'
import { sendEncryptionEnableRequest } from '@/wordManagement/encryptionEnableRequest'
import { sendEncryptionDisableRequest } from '@/wordManagement/encryptionDisableRequest'

type EncryptionMode = 'enable' | 'disable' | 'unlock'

export const encryptionPopupState = reactive({
    visible: false,
    mode: 'unlock' as EncryptionMode,
    working: false,
    password: '',
    repeatedPassword: '',
    error: '',
})

export function showEncryptionPopup(mode: EncryptionMode) {
    encryptionPopupState.mode = mode
    encryptionPopupState.password = ''
    encryptionPopupState.repeatedPassword = ''
    encryptionPopupState.error = ''
    encryptionPopupState.visible = true
}

export function closeEncryptionPopup() {
    encryptionPopupState.visible = false
    encryptionPopupState.password = ''
    encryptionPopupState.repeatedPassword = ''
}

const enable = async (user: InitialDataUser, password: string) => {
    const { keys, privateKey } = await createKeys(password)
    const res = await sendEncryptionEnableRequest(keys)
    if (!res.success) throw new Error(res.error)
    await saveKey(user.user_id, keys.public_key, privateKey)
}

const unlock = async (user: InitialDataUser, password: string) => {
    const keys = user.encryption!
    await saveKey(user.user_id, keys.public_key, await unlockPrivateKey(keys, password))
}

const disable = async (user: InitialDataUser, password: string) => {
    // Throws on a wrong password.
    await unlockPrivateKey(user.encryption!, password)
    // Fetched fresh: the server needs every page and session.
    const [pages, sessions] = await Promise.all([fetchPages(), loadPracticeSessions()])
    const res = await sendEncryptionDisableRequest({
        pages: pages.map(({ id, name, description, words, created_at, updated_at }) =>
            ({ id, name, description, words, created_at, updated_at })),
        sessions: sessions.map(({ id, started_at, last_active_at, duration_seconds }) =>
            ({ id, started_at, last_active_at, duration_seconds })),
    })
    if (!res.success) throw new Error(res.error)
    await deleteKey()
}

const ACTIONS = {
    enable: { run: enable, error: 'Could not turn on encryption.' },
    disable: { run: disable, error: 'Could not turn off encryption. Check your password.' },
    unlock: { run: unlock, error: 'Could not unlock. Check your password.' },
}

export async function submitEncryptionPopup() {
    const { mode, password, repeatedPassword, working } = encryptionPopupState
    const appStore = useAppStore()
    const user = appStore.initialData?.user
    if (working || !user || !password) return
    if (mode === 'enable' && password.length < MIN_PASSWORD_LENGTH) {
        encryptionPopupState.error = `The password needs at least ${MIN_PASSWORD_LENGTH} characters.`
        return
    }
    if (mode === 'enable' && password !== repeatedPassword) {
        encryptionPopupState.error = 'The passwords do not match.'
        return
    }

    encryptionPopupState.working = true
    encryptionPopupState.error = ''
    try {
        await ACTIONS[mode].run(user, password)
        // Unlocking changes nothing on the server.
        if (mode !== 'unlock') await appStore.loadInitialData()
        await appStore.loadPages()
        closeEncryptionPopup()
    } catch (err) {
        console.error(`Encryption popup (${mode}) failed:`, err)
        encryptionPopupState.error = ACTIONS[mode].error
    } finally {
        encryptionPopupState.working = false
    }
}
