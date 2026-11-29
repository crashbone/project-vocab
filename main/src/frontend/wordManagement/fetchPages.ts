import { createDecryptor } from "@/junk/crypto/userCrypto";
import type { PageType } from "./PageType";

export interface PageJSON {
  id: number;
  user_id: string;
  name: string;
  description: string;
  words: string;
  created_at: string // ISO 8601
  updated_at: string | null // ISO 8601; only old pages have it
  type: PageType
}

export const fetchPages = (): Promise<PageJSON[]> => {
  return fetch("/api/page", {
    method: "GET",
    credentials: "include"  // ⚠ must include credentials to send cookies cross-origin
  })
    .then(response => {
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      return response.json(); // resolves to JSON
    })
    .then(async (pages: PageJSON[]) => {
      const decrypt = await createDecryptor();
      return Promise.all(pages.map(async page => ({
        ...page,
        name: await decrypt(page.name),
        description: await decrypt(page.description),
        words: await decrypt(page.words),
        created_at: await decrypt(page.created_at),
        updated_at: page.updated_at && await decrypt(page.updated_at),
      })));
    })
    .catch(err => {
      console.error("Error fetching page:", err);
      throw err; // propagate error to caller
    });
};
