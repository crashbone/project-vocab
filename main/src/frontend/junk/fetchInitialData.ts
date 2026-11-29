import type { EncryptionKeys } from "@/junk/crypto/e2e";

export interface InitialData {
  logged_in: boolean
  user?: InitialDataUser
}

export interface InitialDataUser {
  user_id: string
  initial: string
  is_admin: boolean
  encryption: EncryptionKeys | null // null: end-to-end encryption is off
}

export const fetchInitialData = (): Promise<InitialData> => {
  return fetch("/api/initialData", {
    method: "GET",
    credentials: "include"  // ⚠ must include credentials to send cookies cross-origin
  })
    .then(response => {
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      return response.json(); // resolves to JSON
    })
    .catch(err => {
      throw err; // propagate error to caller
    });
};
