// encryptionEnableRequest.ts
// Same shape as addNewPageRequest.ts. The server encrypts the existing data itself.

import type { EncryptionKeys } from "@/junk/crypto/e2e";
import type { PostRequestResponse } from "./addNewPageRequest";

export const sendEncryptionEnableRequest = (keys: EncryptionKeys): Promise<PostRequestResponse> => {
  return new Promise((resolve) => {
    fetch('/api/encryption/enable', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(keys),
    })
      .then((res) => {
        if (!res.ok) {
          return res.text().then((errText) => {
            throw new Error(`${res.status}: ${errText}`);
          });
        }
        return res.json();
      })
      .then((data) => {
        resolve({ success: true, data });
      })
      .catch((err) => {
        console.error('Failed to turn on encryption:', err);
        resolve({ success: false, error: err.message });
      });
  });
}
