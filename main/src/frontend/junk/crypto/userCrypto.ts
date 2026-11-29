// Encryption for the logged in user; used by the request files only.
import { useAppStore } from '@/stores/appStore'
import { decryptE2e, encryptE2e, E2E_PREFIX } from './e2e'
import { loadKey } from './keyStore'

export type Decrypt = (value: string) => Promise<string>

// Returns a function that opens "e2e1:" values; plain values pass through.
export const createDecryptor = async (): Promise<Decrypt> => {
  const user = useAppStore().initialData?.user
  const key = user?.encryption ? await loadKey(user.user_id, user.encryption.public_key) : undefined
  return async (value) => {
    if (!value?.startsWith(E2E_PREFIX)) return value
    if (!key) throw new Error('Missing encryption key')
    return decryptE2e(key, value)
  }
}

type PageContent = { name: string, description: string, words: string, created_at?: string }

// Page request body: encrypted when end-to-end encryption is on, otherwise unchanged.
// `createdAt` is only sent (encrypted) when it is on.
export const encryptPageData = async <T extends PageContent>(data: T, createdAt?: string): Promise<T> => {
  const publicKey = useAppStore().initialData?.user?.encryption?.public_key
  if (!publicKey) return data
  const encrypt = (value: string) => encryptE2e(publicKey, value)
  return {
    ...data,
    name: await encrypt(data.name),
    description: await encrypt(data.description),
    words: await encrypt(data.words),
    ...(createdAt ? { created_at: await encrypt(createdAt) } : {}),
  }
}
