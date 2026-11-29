// End-to-end encryption with WebCrypto (no imports, so it can run on its own).
// The server writes the same "e2e1:" format; only the browser can read it.

export const E2E_PREFIX = 'e2e1:'
export const MIN_PASSWORD_LENGTH = 8

const PBKDF2_ITERATIONS = 600000
const RSA_MODULUS_BITS = 3072
const WRAPPED_KEY_BYTES = RSA_MODULUS_BITS / 8
const IV_BYTES = 12
const SALT_BYTES = 16
const RSA = { name: 'RSA-OAEP', hash: 'SHA-256' }

// What the server stores. All values are base64.
export type EncryptionKeys = {
  public_key: string // SPKI
  private_key: string // iv + AES-GCM(PKCS8), locked with the password
  salt: string
}

const toBase64 = (bytes: Uint8Array): string =>
  btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''))

const fromBase64 = (text: string) => Uint8Array.from(atob(text), char => char.charCodeAt(0))

const concat = (...parts: Uint8Array[]) => Uint8Array.from(parts.flatMap(part => Array.from(part)))

const randomBytes = (length: number) => crypto.getRandomValues(new Uint8Array(length))

const passwordKey = async (password: string, salt: Uint8Array<ArrayBuffer>) => {
  const material = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey'])
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: PBKDF2_ITERATIONS },
    material, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])
}

// The returned private key cannot be exported again. Throws on a wrong password.
export const unlockPrivateKey = async (keys: EncryptionKeys, password: string): Promise<CryptoKey> => {
  const locked = fromBase64(keys.private_key)
  const pkcs8 = await crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: locked.subarray(0, IV_BYTES) },
    await passwordKey(password, fromBase64(keys.salt)),
    locked.subarray(IV_BYTES))
  return crypto.subtle.importKey('pkcs8', pkcs8, RSA, false, ['decrypt'])
}

export const createKeys = async (password: string): Promise<{ keys: EncryptionKeys, privateKey: CryptoKey }> => {
  const pair = await crypto.subtle.generateKey(
    { ...RSA, modulusLength: RSA_MODULUS_BITS, publicExponent: new Uint8Array([1, 0, 1]) },
    true, ['encrypt', 'decrypt'])
  const salt = randomBytes(SALT_BYTES)
  const iv = randomBytes(IV_BYTES)
  const locked = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv },
    await passwordKey(password, salt),
    await crypto.subtle.exportKey('pkcs8', pair.privateKey))
  const keys: EncryptionKeys = {
    public_key: toBase64(new Uint8Array(await crypto.subtle.exportKey('spki', pair.publicKey))),
    private_key: toBase64(concat(iv, new Uint8Array(locked))),
    salt: toBase64(salt),
  }
  return { keys, privateKey: await unlockPrivateKey(keys, password) }
}

export const encryptE2e = async (publicKey: string, text: string): Promise<string> => {
  const rsaKey = await crypto.subtle.importKey('spki', fromBase64(publicKey), RSA, false, ['encrypt'])
  const rawAesKey = randomBytes(32)
  const aesKey = await crypto.subtle.importKey('raw', rawAesKey, 'AES-GCM', false, ['encrypt'])
  const iv = randomBytes(IV_BYTES)
  const wrappedKey = await crypto.subtle.encrypt({ name: 'RSA-OAEP' }, rsaKey, rawAesKey)
  const ciphertext = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, aesKey, new TextEncoder().encode(text))
  return E2E_PREFIX + toBase64(concat(new Uint8Array(wrappedKey), iv, new Uint8Array(ciphertext)))
}

export const decryptE2e = async (privateKey: CryptoKey, value: string): Promise<string> => {
  const bytes = fromBase64(value.slice(E2E_PREFIX.length))
  const ivEnd = WRAPPED_KEY_BYTES + IV_BYTES
  const rawAesKey = await crypto.subtle.decrypt({ name: 'RSA-OAEP' }, privateKey, bytes.subarray(0, WRAPPED_KEY_BYTES))
  const aesKey = await crypto.subtle.importKey('raw', rawAesKey, 'AES-GCM', false, ['decrypt'])
  const plain = await crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: bytes.subarray(WRAPPED_KEY_BYTES, ivEnd) }, aesKey, bytes.subarray(ivEnd))
  return new TextDecoder().decode(plain)
}
