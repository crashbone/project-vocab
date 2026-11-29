// The unlocked private key of this browser (IndexedDB can hold a non-extractable CryptoKey).

const DB_NAME = 'vocab'
const STORE = 'keys'
const RECORD = 'e2e'

type StoredKey = { userId: string, publicKey: string, privateKey: CryptoKey }

const runOnStore = <T>(mode: IDBTransactionMode, run: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> =>
  new Promise((resolve, reject) => {
    const open = indexedDB.open(DB_NAME, 1)
    open.onupgradeneeded = () => open.result.createObjectStore(STORE)
    open.onerror = () => reject(open.error)
    open.onsuccess = () => {
      const db = open.result
      const transaction = db.transaction(STORE, mode)
      const request = run(transaction.objectStore(STORE))
      transaction.oncomplete = () => { db.close(); resolve(request.result) }
      transaction.onabort = () => { db.close(); reject(transaction.error) }
    }
  })

export const saveKey = async (userId: string, publicKey: string, privateKey: CryptoKey): Promise<void> => {
  await runOnStore('readwrite', store => store.put({ userId, publicKey, privateKey } satisfies StoredKey, RECORD))
}

// A key stored for another user or another public key counts as missing.
export const loadKey = async (userId: string, publicKey: string): Promise<CryptoKey | undefined> => {
  const stored: StoredKey | undefined = await runOnStore('readonly', store => store.get(RECORD))
  return stored?.userId === userId && stored.publicKey === publicKey ? stored.privateKey : undefined
}

export const deleteKey = async (): Promise<void> => {
  await runOnStore('readwrite', store => store.delete(RECORD))
}
