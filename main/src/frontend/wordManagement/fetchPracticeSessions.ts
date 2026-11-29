import { createDecryptor, type Decrypt } from "@/junk/crypto/userCrypto";
import type { PracticeSessionJSON } from "@/junk/util/practiceStats";

// With end-to-end encryption the times arrive locked in `data`.
export type RawPracticeSessionJSON = PracticeSessionJSON | { id: number, page_id: number, data: string };

export const decryptPracticeSession = async (decrypt: Decrypt, session: RawPracticeSessionJSON): Promise<PracticeSessionJSON> => {
  if (!("data" in session)) return session;
  const { data, ...ids } = session;
  return { ...ids, ...JSON.parse(await decrypt(data)) };
};

export const loadPracticeSessions = async (): Promise<PracticeSessionJSON[]> => {
  const response = await fetch("/api/practiceSessions", { method: "GET", credentials: "include" });
  if (!response.ok) {
    throw new Error(`HTTP error! Status: ${response.status}`);
  }
  const sessions: RawPracticeSessionJSON[] = await response.json();
  const decrypt = await createDecryptor();
  return Promise.all(sessions.map(session => decryptPracticeSession(decrypt, session)));
};

// Does not throw: without sessions the dashboard still works (empty "Frequent").
export const fetchPracticeSessions = (): Promise<PracticeSessionJSON[]> => {
  return loadPracticeSessions()
    .catch(err => {
      console.error("Error fetching practice sessions:", err);
      return [];
    });
};
