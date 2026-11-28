// deployPreviewRequest.ts
// What a deploy would do: the SQL migrations and whether this machine is the server (admin only)

export interface DeployMigration {
  name: string;
  changed_at: string | null; // YYYY-MM-DD, null if not committed
  applied_at: string | null; // null if pending
}

export interface DeployPreview {
  server: boolean;
  migrations: DeployMigration[];
}

export interface DeployPreviewResponse {
  success: boolean;
  data?: DeployPreview;
  error?: string;
}

export const sendDeployPreviewRequest = (): Promise<DeployPreviewResponse> => {
  return new Promise((resolve) => {
    fetch('/api/admin/deployPreview')
      .then((res) => {
        if (!res.ok) {
          return res.text().then((errText) => {
            throw new Error(`${res.status}: ${errText}`);
          });
        }
        return res.json();
      })
      .then((data) => {
        if (!Array.isArray(data?.migrations)) {
          throw new Error('Unexpected response from the server');
        }
        resolve({ success: true, data });
      })
      .catch((err) => {
        console.error('Failed to load deploy preview:', err);
        resolve({ success: false, error: err.message });
      });
  });
}
