import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE || '/api';

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

export function getImagePreviewUrl(fileId) {
  return `${API_BASE}/files/${fileId}/preview`;
}

export async function fetchHealth() {
  const { data } = await api.get('/health');
  return data;
}

export async function fetchModels() {
  const { data } = await api.get('/models');
  return data;
}

export async function unloadModels() {
  const { data } = await api.post('/models/unload');
  return data;
}

export async function fetchSettings() {
  const { data } = await api.get('/settings');
  return data;
}

export async function updateSettings(payload) {
  const { data } = await api.put('/settings', payload);
  return data;
}

export async function fetchSessions() {
  const { data } = await api.get('/sessions');
  return data;
}

export async function createSession(title = 'New Chat') {
  const { data } = await api.post('/sessions', { title });
  return data;
}

export async function renameSession(sessionId, title) {
  const { data } = await api.patch(`/sessions/${sessionId}`, { title });
  return data;
}

export async function deleteSession(sessionId) {
  const { data } = await api.delete(`/sessions/${sessionId}`);
  return data;
}

export async function fetchMessages(sessionId) {
  const { data } = await api.get(`/sessions/${sessionId}/messages`);
  return data;
}

export async function fetchFiles(sessionId = null) {
  const params = sessionId ? { session_id: sessionId } : {};
  const { data } = await api.get('/files', { params });
  return data;
}

export async function uploadFiles(fileList, sessionId = null) {
  const formData = new FormData();
  for (const file of fileList) {
    formData.append('files', file);
  }
  if (sessionId) {
    formData.append('session_id', sessionId);
  }
  const { data } = await api.post('/files/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function fetchExtractedText(fileId) {
  const { data } = await api.get(`/files/${fileId}/text`);
  return data;
}

export async function deleteFile(fileId) {
  const { data } = await api.delete(`/files/${fileId}`);
  return data;
}

/**
 * Stream chat responses over Server-Sent Events (SSE) using Fetch ReadableStream.
 */
export async function streamChat(payload, handlers = {}, signal = undefined) {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errJson = await response.json();
      detail = errJson.detail || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const dispatchEvent = (rawBlock) => {
    const lines = rawBlock.split(/\r?\n/);
    let eventName = 'message';
    const dataLines = [];

    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;

    const rawData = dataLines.join('\n');
    let parsed = rawData;
    try {
      parsed = JSON.parse(rawData);
    } catch {
      // keep raw string
    }

    if (eventName === 'token') handlers.onToken?.(parsed.token || '');
    else if (eventName === 'thinking') handlers.onThinking?.(parsed.token || '');
    else if (eventName === 'status') handlers.onStatus?.(parsed);
    else if (eventName === 'sources') handlers.onSources?.(parsed.sources || []);
    else if (eventName === 'notice') handlers.onNotice?.(parsed);
    else if (eventName === 'session_updated') handlers.onSessionUpdated?.(parsed);
    else if (eventName === 'user_message') handlers.onUserMessage?.(parsed);
    else if (eventName === 'done') handlers.onDone?.(parsed.message);
    else if (eventName === 'error') handlers.onError?.(parsed.message || 'Streaming error');
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || '';
    for (const block of blocks) {
      if (block.trim()) dispatchEvent(block);
    }
  }

  if (buffer.trim()) {
    dispatchEvent(buffer);
  }
}
