import type { PracticeSessionJSON } from "@/junk/util/practiceStats";

// Does not throw: without sessions the dashboard still works (empty "Frequent").
export const fetchPracticeSessions = (): Promise<PracticeSessionJSON[]> => {
  return fetch("/api/practiceSessions", { method: "GET", credentials: "include" })
    .then(response => {
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      return response.json();
    })
    .catch(err => {
      console.error("Error fetching practice sessions:", err);
      return [];
    });
};
