import { useAppStore } from '@/stores/appStore'
import { showContextMenu } from '@/NonPageComponents/ContextMenu/contextMenu'
import { showDeployPopup } from '@/NonPageComponents/DeployPopup/deployPopup'
import { showEncryptionPopup } from '@/NonPageComponents/EncryptionPopup/encryptionPopup'
import { logout } from '@/junk/session'

// Shared menu for the profile button on the dashboard and the words page.
export const openProfileMenu = (event: Event) => {
    const user = useAppStore().initialData?.user
    const items = [
        user?.encryption
            ? { name: 'Turn off encryption', click: () => showEncryptionPopup('disable') }
            : { name: 'Encrypt my data', click: () => showEncryptionPopup('enable') },
        ...(user?.is_admin ? [{ name: 'Deploy', click: showDeployPopup }] : []),
        { name: 'Logout', click: logout },
    ]
    showContextMenu({ event, placement: 'bottom', align: 'end', items })
}
