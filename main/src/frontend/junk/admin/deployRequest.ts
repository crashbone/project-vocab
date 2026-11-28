// deployRequest.ts
// Starts the deploy script on the backend with the chosen SQL migrations (admin only)

export interface DeployRequestResponse {
  success: boolean;
  error?: string;
}

export const sendDeployRequest = (migrations: string[]): Promise<DeployRequestResponse> => {
  return new Promise((resolve) => {
    fetch('/api/admin/deploy', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ migrations }),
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
        if (data?.status !== 'success') {
          throw new Error('Unexpected response from the server');
        }
        resolve({ success: true });
      })
      .catch((err) => {
        console.error('Failed to deploy:', err);
        resolve({ success: false, error: err.message });
      });
  });
}
