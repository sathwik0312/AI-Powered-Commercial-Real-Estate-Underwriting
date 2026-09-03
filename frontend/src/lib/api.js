// Minimal SSE-over-fetch client for the streaming analyze endpoint, plus a
// helper to pull a pre-loaded sample file as a File object. Native
// EventSource can't do POST bodies (and we need to POST files), so we read
// the streamed response body directly and split it into SSE frames ourselves
// — same pattern as Compliance Auditor's streamAudit().

export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export async function fetchSampleFile(sampleId, filename, mimeType) {
  const res = await fetch(`${API_BASE}/api/samples/${sampleId}`);
  if (!res.ok) {
    throw new Error(`Failed to load sample "${sampleId}" (HTTP ${res.status})`);
  }
  const blob = await res.blob();
  return new File([blob], filename, { type: mimeType || blob.type });
}

export async function streamAnalyze(omFile, rrFile, onEvent, signal) {
  const formData = new FormData();
  formData.append('om_file', omFile);
  formData.append('rr_file', rrFile);

  const response = await fetch(`${API_BASE}/api/analyze/stream`, {
    method: 'POST',
    body: formData,
    signal,
  });

  if (!response.ok || !response.body) {
    let detail = response.statusText;
    try {
      const err = await response.json();
      detail = err.detail || detail;
    } catch {
      /* body wasn't JSON, fall back to statusText */
    }
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split('\n\n');
    buffer = frames.pop() ?? '';
    for (const frame of frames) {
      if (!frame.trim()) continue;
      let event = 'message';
      let data = '';
      for (const line of frame.split('\n')) {
        if (line.startsWith('event: ')) event = line.slice(7);
        else if (line.startsWith('data: ')) data = line.slice(6);
      }
      // Parsing failures are handled here (fall back to the raw string);
      // deliberately kept outside this try so an exception thrown BY
      // onEvent itself (e.g. to abort on an "error" SSE event) propagates
      // to the caller instead of being mistaken for a parse failure and
      // silently swallowed.
      let parsed;
      try {
        parsed = JSON.parse(data);
      } catch {
        parsed = data;
      }
      onEvent({ event, data: parsed });
    }
  }
}
