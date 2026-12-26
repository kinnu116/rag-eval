const API_BASE = '/api';

async function _handleResponse(res) {
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

// ---- Projects ----
export async function fetchProjects() {
  return _handleResponse(await fetch(`${API_BASE}/projects`));
}

export async function fetchProject(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}`));
}

export async function createProject({ name, description }) {
  return _handleResponse(await fetch(`${API_BASE}/projects`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description })
  }));
}

export async function archiveProject(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}`, { method: 'DELETE' }));
}

// ---- Upload ----
export async function uploadProjectZip(projectId, file, onProgress) {
  const formData = new FormData();
  formData.append('file', file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}/projects/${projectId}/upload`);

    if (xhr.upload && onProgress) {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          const percent = Math.round((event.loaded / event.total) * 100);
          onProgress(percent);
        }
      };
    }

    xhr.onload = () => {
      try {
        const responseData = JSON.parse(xhr.responseText || '{}');
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(responseData);
        } else {
          reject(new Error(responseData.detail || `Upload failed with status ${xhr.status}`));
        }
      } catch (err) {
        reject(new Error(`Failed to parse upload response (${xhr.status})`));
      }
    };

    xhr.onerror = () => reject(new Error('Network error during ZIP upload.'));
    xhr.send(formData);
  });
}

// ---- Analysis ----
export async function fetchProjectAnalysis(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/analysis`));
}

// ---- Readiness ----
export async function fetchProjectReadiness(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/readiness`));
}

// ---- Adapter ----
export async function fetchAdapter(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/adapter`));
}

export async function upsertAdapter(projectId, adapterConfig) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/adapter`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(adapterConfig)
  }));
}

export async function validateAdapter(projectId, adapterConfig) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/adapter/validate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(adapterConfig)
  }));
}

// ---- Datasets ----
export async function fetchDatasets() {
  return _handleResponse(await fetch(`${API_BASE}/datasets`));
}

export async function createDataset({ name, description }) {
  return _handleResponse(await fetch(`${API_BASE}/datasets`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description })
  }));
}

export async function fetchDataset(datasetId) {
  return _handleResponse(await fetch(`${API_BASE}/datasets/${datasetId}`));
}

// ---- Test Cases ----
export async function fetchTestCases(datasetId) {
  return _handleResponse(await fetch(`${API_BASE}/datasets/${datasetId}/test-cases`));
}

export async function createTestCase(datasetId, { question, reference_answer, category }) {
  return _handleResponse(await fetch(`${API_BASE}/datasets/${datasetId}/test-cases`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, reference_answer, category })
  }));
}

export async function updateTestCase(testCaseId, updates) {
  return _handleResponse(await fetch(`${API_BASE}/test-cases/${testCaseId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates)
  }));
}

export async function deleteTestCase(testCaseId) {
  return _handleResponse(await fetch(`${API_BASE}/test-cases/${testCaseId}`, { method: 'DELETE' }));
}

// ---- Dataset Versions ----
export async function createDatasetVersion(datasetId, { name, description } = {}) {
  return _handleResponse(await fetch(`${API_BASE}/datasets/${datasetId}/versions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description })
  }));
}

export async function fetchDatasetVersions(datasetId) {
  return _handleResponse(await fetch(`${API_BASE}/datasets/${datasetId}/versions`));
}

// ---- Processes (Phase 3) ----
export async function fetchProcessState(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/process`));
}

export async function startProcess(projectId, opts = {}) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/process/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(opts)
  }));
}

export async function stopProcess(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/process/stop`, { method: 'POST' }));
}

export async function fetchProcessLogs(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/process/logs`));
}

export async function checkEntrypoint(projectId) {
  return _handleResponse(await fetch(`${API_BASE}/projects/${projectId}/process/entrypoint`));
}
