// Login is all or nothing: Google, then (end-to-end users) the password.
import { useAppStore } from '@/stores/appStore'
import type { InitialDataUser } from '@/junk/fetchInitialData'
import { deleteKey, loadKey } from '@/junk/crypto/keyStore'
import { clearAllPageStates } from '@/junk/pageStateService'
import { toDashboard, toLandingPage } from '@/junk/router'
import { showConfirmationPopup, closeConfirmationPopup } from '@/NonPageComponents/ConfirmationPopup/confirmationPopup'
import { showEncryptionPopup } from '@/NonPageComponents/EncryptionPopup/encryptionPopup'
import { sendLogoutRequest } from '@/wordManagement/logoutRequest'
import { clearAllMarkers } from '@/wordManagement/markerStore'

// sessionStorage: set right after the Google login, the only moment the unlock popup may appear.
const FRESH_LOGIN_KEY = 'vocab:freshLogin'

export const markFreshLogin = async () => {
    await deleteKey()
    sessionStorage.setItem(FRESH_LOGIN_KEY, '1')
}

// For a logged in user: loads the pages, or asks for the password, or logs out.
export const startSession = async (user: InitialDataUser) => {
    if (user.encryption && !(await loadKey(user.user_id, user.encryption.public_key))) {
        if (!sessionStorage.getItem(FRESH_LOGIN_KEY)) {
            await logout()
            return
        }
        toDashboard()
        showEncryptionPopup('unlock')
        return
    }
    sessionStorage.removeItem(FRESH_LOGIN_KEY)
    await useAppStore().loadPages()
}

// Also removes the user's data from this browser. View settings (difficulty etc.) stay.
export const logout = async (): Promise<boolean> => {
    const appStore = useAppStore()
    const res = await sendLogoutRequest()
    if (!res.success) {
        showConfirmationPopup({
            title: 'Could not log out.',
            buttons: [{ name: 'OK', click: closeConfirmationPopup }],
        })
        return false
    }
    appStore.initialData = { logged_in: false }
    appStore.dashboardModel = undefined
    toLandingPage()
    sessionStorage.removeItem(FRESH_LOGIN_KEY)
    clearAllPageStates()
    clearAllMarkers()
    await deleteKey()
    return true
}
