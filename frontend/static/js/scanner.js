// scanner.js — Live Face Recognition Scanner
// Captures frames → sends to /scanner/process_frame → draws bounding boxes

const socket = io();

let stream = null;
let scanInterval = null;
let isScanning = false;
let isPaused = false;
let captureCount = 0;
const SCAN_INTERVAL_MS = 10000; // scan every 10 seconds
const MAX_CAPTURES = 4;

const video    = document.getElementById('videoFeed');
const canvas   = document.getElementById('overlayCanvas');
const ctx      = canvas.getContext('2d');
const logEl    = document.getElementById('detectionLog');
const listEl   = document.getElementById('attendanceList');

// Attendance map: studentId -> { name, rollNo, count }
const attendanceMap = {};

// ── Start scanner ─────────────────────────────────────
async function startScanner() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720, facingMode: 'user' }
    });
    video.srcObject = stream;
    await video.play();

    syncCanvasSize();

    isScanning = true;
    isPaused = false;
    captureCount = 0;

    document.getElementById('btnStart').classList.add('hidden');
    document.getElementById('btnPause').classList.remove('hidden');
    document.getElementById('btnStop').classList.remove('hidden');
    document.getElementById('scanLine').style.display = 'block';

    clearLog();
    addLog('📷 Camera started — scanning…');
    scanInterval = setInterval(doCapture, SCAN_INTERVAL_MS);
    doCapture(); // immediate first scan

    updateSlotStats();
    setInterval(updateSlotStats, 15000);
  } catch (err) {
    alert('Camera access denied: ' + err.message);
  }
}

// ── Pause / Resume ─────────────────────────────────────
function pauseScanner() {
  if (!isPaused) {
    clearInterval(scanInterval);
    isPaused = true;
    document.getElementById('btnPause').textContent = '▶ Resume';
    addLog('⏸ Scanning paused');
  } else {
    scanInterval = setInterval(doCapture, SCAN_INTERVAL_MS);
    isPaused = false;
    document.getElementById('btnPause').textContent = '⏸ Pause';
    addLog('▶ Scanning resumed');
    doCapture();
  }
}

// ── Stop & finalize ─────────────────────────────────────
async function stopScanner() {
  if (!confirm('Stop scanning and finalize this slot? Absent alerts will be sent.')) return;

  clearInterval(scanInterval);
  isScanning = false;

  if (stream) {
    stream.getTracks().forEach(t => t.stop());
    stream = null;
  }

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  document.getElementById('btnStart').classList.remove('hidden');
  document.getElementById('btnPause').classList.add('hidden');
  document.getElementById('btnStop').classList.add('hidden');
  document.getElementById('scanLine').style.display = 'none';

  const slotNum = document.getElementById('slotSelect').value;
  const res = await fetch('/scanner/finalize_slot', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ slot_number: parseInt(slotNum) })
  });
  const data = await res.json();
  addLog(`✅ Slot ${slotNum} finalized — ${data.absent_count} absent, ${data.alerts_sent} alerts sent`);
}

// ── Capture & send frame ────────────────────────────────
async function doCapture() {
  if (!isScanning || isPaused) return;
  if (!video.videoWidth) return;

  syncCanvasSize();

  // Draw frame to an off-screen canvas, get base64
  const offscreen = document.createElement('canvas');
  offscreen.width  = video.videoWidth;
  offscreen.height = video.videoHeight;
  const oc = offscreen.getContext('2d');
  oc.drawImage(video, 0, 0);
  const frameB64 = offscreen.toDataURL('image/jpeg', 0.85);

  const slotNum = parseInt(document.getElementById('slotSelect').value);
  const capIdx  = parseInt(document.getElementById('captureSelect').value);

  captureCount++;
  document.getElementById('hudCapture').textContent = `Cap: ${captureCount}/${MAX_CAPTURES}`;

  try {
    const res = await fetch('/scanner/process_frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ frame: frameB64, slot_number: slotNum, capture_index: capIdx })
    });
    const data = await res.json();
    if (data.matches) {
      drawOverlay(data.matches);
      updateDetectionUI(data.matches);
      document.getElementById('hudFaces').textContent = `Faces: ${data.total_faces}`;
    }
  } catch (err) {
    addLog('⚠ Network error: ' + err.message);
  }
}

// ── Draw bounding boxes ─────────────────────────────────
function drawOverlay(matches) {
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  matches.forEach(m => {
    if (!m.bbox) return;
    const [top, right, bottom, left] = m.bbox;
    const scaleX = canvas.width  / video.videoWidth;
    const scaleY = canvas.height / video.videoHeight;

    const x = left   * scaleX;
    const y = top    * scaleY;
    const w = (right  - left) * scaleX;
    const h = (bottom - top)  * scaleY;

    // Box
    ctx.strokeStyle = m.detection_count >= 2 ? '#22c55e' : '#6366f1';
    ctx.lineWidth   = 2;
    ctx.shadowColor = ctx.strokeStyle;
    ctx.shadowBlur  = 8;
    ctx.strokeRect(x, y, w, h);
    ctx.shadowBlur  = 0;

    // Corner accents
    const cLen = 14;
    ctx.lineWidth = 3;
    [
      [x, y, x+cLen, y, x, y+cLen],
      [x+w, y, x+w-cLen, y, x+w, y+cLen],
      [x, y+h, x+cLen, y+h, x, y+h-cLen],
      [x+w, y+h, x+w-cLen, y+h, x+w, y+h-cLen],
    ].forEach(([x1,y1,x2,y2,x3,y3]) => {
      ctx.beginPath(); ctx.moveTo(x2,y2); ctx.lineTo(x1,y1); ctx.lineTo(x3,y3); ctx.stroke();
    });

    // Label background
    const label = `${m.name} (${m.confidence}%)`;
    ctx.font = '600 13px DM Sans, sans-serif';
    const tw = ctx.measureText(label).width;
    ctx.fillStyle = m.detection_count >= 2 ? 'rgba(34,197,94,0.85)' : 'rgba(99,102,241,0.85)';
    ctx.fillRect(x, y - 24, tw + 16, 22);

    ctx.fillStyle = '#fff';
    ctx.fillText(label, x + 8, y - 7);
  });
}

// ── Detection log & attendance list ────────────────────
function updateDetectionUI(matches) {
  const now = new Date().toLocaleTimeString();
  matches.forEach(m => {
    addLog(`[${now}] ${m.roll_no} — ${m.name} (${m.confidence}%) — Det ${m.detection_count}/4`);

    if (!attendanceMap[m.student_id]) {
      attendanceMap[m.student_id] = { name: m.name, rollNo: m.roll_no, count: 0, status: 'absent' };
    }
    attendanceMap[m.student_id].count = m.detection_count;
    attendanceMap[m.student_id].status = m.status;
  });
  refreshAttendanceList();
}

function refreshAttendanceList() {
  if (!Object.keys(attendanceMap).length) return;
  listEl.innerHTML = '';
  Object.values(attendanceMap).forEach(s => {
    const div = document.createElement('div');
    div.className = 'att-entry';
    div.innerHTML = `
      <div>
        <div class="att-entry-name">${s.name}</div>
        <div class="att-entry-roll">${s.rollNo}</div>
      </div>
      <div style="text-align:right">
        <span class="badge badge-${s.status === 'present' ? 'green' : 'red'}">${s.status}</span>
        <div class="att-entry-count">${s.count}/4</div>
      </div>`;
    listEl.appendChild(div);
  });
}

function addLog(msg) {
  const empty = logEl.querySelector('.log-empty');
  if (empty) empty.remove();
  const div = document.createElement('div');
  div.className = 'log-entry';
  div.textContent = msg;
  logEl.prepend(div);
  // keep max 50 entries
  while (logEl.children.length > 50) logEl.lastChild.remove();
}

function clearLog() {
  logEl.innerHTML = '';
}

// ── Slot stats ──────────────────────────────────────────
async function updateSlotStats() {
  const slotNum = document.getElementById('slotSelect').value;
  try {
    const res  = await fetch(`/scanner/slot_status/${slotNum}`);
    const data = await res.json();
    document.getElementById('ssPresent').textContent = data.present;
    document.getElementById('ssAbsent').textContent  = data.absent;
    document.getElementById('ssTotal').textContent   = data.total;
  } catch (_) {}
}

// ── Canvas size sync ────────────────────────────────────
function syncCanvasSize() {
  canvas.width  = video.videoWidth  || video.clientWidth;
  canvas.height = video.videoHeight || video.clientHeight;
}

window.addEventListener('resize', syncCanvasSize);
video.addEventListener('loadedmetadata', syncCanvasSize);

// ── Socket.io real-time updates ─────────────────────────
socket.on('detection_update', data => {
  if (data.matches && data.matches.length) {
    updateDetectionUI(data.matches);
  }
});

// ── Slot select change → refresh stats ─────────────────
document.getElementById('slotSelect').addEventListener('change', updateSlotStats);
