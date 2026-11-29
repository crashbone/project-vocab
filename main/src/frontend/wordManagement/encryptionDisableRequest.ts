// encryptionDisableRequest.ts
// Same shape as addNewPageRequest.ts. Carries every page and session, decrypted.

import type { PracticeSessionJSON } from "@/junk/util/practiceStats";
import type { PostRequestResponse } from "./addNewPageRequest";
import type { PageJSON } from "./fetchPages";

export type EncryptionDisableDataType = {
  pages: Pick<PageJSON, 'id' | 'name' | 'description' | 'words' | 'created_at' | 'updated_at'>[];
  sessions: Omit<PracticeSessionJSON, 'page_id'>[];
}

export const sendEncryptionDisableRequest = (requestData: EncryptionDisableDataType): Promise<PostRequestResponse> => {
  return new Promise((resolve) => {
    fetch('/api/encryption/disable', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestData),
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
        console.error('Failed to turn off encryption:', err);
        resolve({ success: false, error: err.message });
      });
  });
}
