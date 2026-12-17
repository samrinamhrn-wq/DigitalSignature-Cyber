"""InforSigned — Sistem Administrasi & Tanda Tangan Digital Multi-Format.
Universitas PGRI Semarang (UPGRIS) — Program Studi Informatika.
Jalankan: python -m streamlit run app.py
"""
import base64
import html
from pathlib import Path

import cv2
import fitz
import numpy as np
import streamlit as st

from core import doc_generator, key_manager as km, letter_store
from core import media_processor, pdf_processor, qr_handler, supabase_store, workflow
from core.key_manager import KeyManagerError
from core.media_processor import MediaError
from core.pdf_processor import PdfError

KEYS_DIR = Path(__file__).resolve().parent / "keys"

st.set_page_config(
    page_title="InforSigned Administrasi Digital UPGRIS",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _esc(value: object) -> str:
    return html.escape(str(value or ""))


# ------------------------------------------------------------------ LIVE AUTO QR SCANNER COMPONENT
_QR_SCANNER_HTML = """
<div class="scanner-wrap">
  <div class="scanner-topbar">
    <div id="scan-status" class="scan-pill scanning">
      <span class="pulse-dot"></span>
      <span id="scan-status-text">Mengaktifkan kamera...</span>
    </div>
    <div class="scanner-actions">
      <button id="btn-retry-cam" type="button" class="sc-btn">🔄 Mulai Kamera</button>
      <button id="btn-switch-cam" type="button" class="sc-btn" style="display:none;">📷 Ganti Kamera</button>
      <button id="btn-rescan" type="button" class="sc-btn sc-btn-primary" style="display:none;">🔄 Scan Ulang</button>
    </div>
  </div>
  <div class="video-box" id="video-box">
    <video id="qr-video" autoplay playsinline muted></video>
    <div class="reticle" id="reticle">
      <span class="corner tl"></span>
      <span class="corner tr"></span>
      <span class="corner bl"></span>
      <span class="corner br"></span>
      <div class="scan-line" id="scan-line"></div>
    </div>
    <div id="cam-error" class="cam-error" style="display:none;"></div>
  </div>
  <div class="scanner-hint">
    Klik <b>Allow</b> jika browser meminta izin kamera, lalu dekatkan QR Code ke kotak kuning &mdash; sistem memindai otomatis tanpa klik.
  </div>
</div>
"""

_QR_SCANNER_CSS = """
:host {
    display: block;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}
.scanner-wrap {
    background: #EEF3F9;
    border: 1px solid #CFD9E6;
    border-radius: 12px;
    padding: 0.75rem;
}
.scanner-topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.65rem;
}
.scan-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.32rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.78rem;
    font-weight: 700;
}
.scan-pill.scanning {
    background: #E1EAF4;
    color: #0F3A68;
}
.scan-pill.detected {
    background: #DCFCE7;
    color: #15803D;
}
.scan-pill.error {
    background: #FEE2E2;
    color: #B91C1C;
}
.pulse-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #D99B16;
    animation: pulse 1.4s infinite ease-in-out;
}
.scan-pill.detected .pulse-dot {
    background: #16A34A;
    animation: none;
}
.scan-pill.error .pulse-dot {
    background: #DC2626;
    animation: none;
}
@keyframes pulse {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.35); opacity: 0.55; }
}
.scanner-actions {
    display: flex;
    gap: 0.4rem;
}
.sc-btn {
    border: 1px solid #B8C7DA;
    background: #FFFFFF;
    color: #0F3A68;
    font-weight: 600;
    font-size: 0.76rem;
    padding: 0.34rem 0.7rem;
    border-radius: 8px;
    cursor: pointer;
}
.sc-btn:hover { background: #E2EAF4; }
.sc-btn-primary {
    background: #0F3A68;
    border-color: #0F3A68;
    color: #FFFFFF;
}
.sc-btn-primary:hover { background: #0A284A; }
.video-box {
    position: relative;
    width: 100%;
    aspect-ratio: 4 / 3;
    max-height: 360px;
    background: #0A192F;
    border-radius: 10px;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
}
video {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}
.reticle {
    position: absolute;
    width: 58%;
    max-width: 230px;
    aspect-ratio: 1 / 1;
    pointer-events: none;
}
.corner {
    position: absolute;
    width: 24px;
    height: 24px;
    border-color: #F4B41A;
    border-style: solid;
    transition: border-color 0.2s ease;
}
.reticle.found .corner { border-color: #22C55E; }
.tl { top: 0; left: 0; border-width: 4px 0 0 4px; border-top-left-radius: 8px; }
.tr { top: 0; right: 0; border-width: 4px 4px 0 0; border-top-right-radius: 8px; }
.bl { bottom: 0; left: 0; border-width: 0 0 4px 4px; border-bottom-left-radius: 8px; }
.br { bottom: 0; right: 0; border-width: 0 4px 4px 0; border-bottom-right-radius: 8px; }
.scan-line {
    position: absolute;
    left: 6%;
    right: 6%;
    height: 2px;
    background: rgba(244, 180, 26, 0.9);
    box-shadow: 0 0 8px rgba(244, 180, 26, 0.75);
    animation: sweep 2.1s infinite ease-in-out;
}
.reticle.found .scan-line { display: none; }
@keyframes sweep {
    0%, 100% { top: 10%; }
    50% { top: 88%; }
}
.cam-error {
    position: absolute;
    inset: 0;
    background: rgba(10, 25, 47, 0.92);
    color: #F8FAFC;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 1.25rem;
    font-size: 0.85rem;
    line-height: 1.5;
}
.scanner-hint {
    margin-top: 0.55rem;
    font-size: 0.77rem;
    color: #526277;
    text-align: center;
}
"""

_QR_SCANNER_JS = """
export default function(component) {
    if (window.__infsScannerCleanup) {
        try { window.__infsScannerCleanup(); } catch (_) {}
    }

    const { setTriggerValue, parentElement } = component;
    const video = parentElement.getElementById('qr-video');
    const statusPill = parentElement.getElementById('scan-status');
    const statusText = parentElement.getElementById('scan-status-text');
    const reticle = parentElement.getElementById('reticle');
    const camError = parentElement.getElementById('cam-error');
    const btnRescan = parentElement.getElementById('btn-rescan');
    const btnSwitch = parentElement.getElementById('btn-switch-cam');
    const btnRetry = parentElement.getElementById('btn-retry-cam');

    let stream = null;
    let stopped = false;
    let scanning = true;
    let detector = null;
    let jsQrLoaded = Boolean(window.jsQR);
    let jsQrFailed = false;
    let scanTimer = null;
    let tickCount = 0;
    let lastFallbackAt = 0;
    let devices = [];
    let deviceIdx = 0;
    const fullCanvas = document.createElement('canvas');
    const fullCtx = fullCanvas.getContext('2d', { willReadFrequently: true });
    const roiCanvas = document.createElement('canvas');
    const roiCtx = roiCanvas.getContext('2d', { willReadFrequently: true });

    function setStatus(cls, text) {
        statusPill.className = 'scan-pill ' + cls;
        statusText.textContent = text;
    }

    function stopStream() {
        if (stream) {
            stream.getTracks().forEach(t => t.stop());
            stream = null;
        }
        if (video) {
            video.srcObject = null;
        }
    }

    function loadScript(src, onOk, onErr) {
        const s = document.createElement('script');
        s.src = src;
        s.async = true;
        s.onload = onOk;
        s.onerror = onErr;
        document.head.appendChild(s);
    }

    function ensureJsQR() {
        if (window.jsQR) {
            jsQrLoaded = true;
            return;
        }
        if (window.__infsJsQrLoading) return;
        window.__infsJsQrLoading = true;
        loadScript(
            'https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js',
            () => { jsQrLoaded = Boolean(window.jsQR); },
            () => {
                loadScript(
                    'https://unpkg.com/jsqr@1.4.0/dist/jsQR.js',
                    () => { jsQrLoaded = Boolean(window.jsQR); },
                    () => { jsQrFailed = true; }
                );
            }
        );
    }

    async function initDetector() {
        ensureJsQR();
        if ('BarcodeDetector' in window) {
            try {
                const fmts = await window.BarcodeDetector.getSupportedFormats();
                if (fmts && fmts.includes('qr_code')) {
                    detector = new window.BarcodeDetector({ formats: ['qr_code'] });
                }
            } catch (_) {}
        }
    }

    function onDetected(text) {
        if (!text || !scanning) return;
        scanning = false;
        reticle.classList.add('found');
        btnRescan.style.display = 'inline-block';
        setStatus('detected', 'QR Terdeteksi! Memverifikasi...');
        setTriggerValue('qr_text', text);
    }

    async function acquireStream(constraints) {
        try {
            return await navigator.mediaDevices.getUserMedia(constraints);
        } catch (err) {
            // Tunggu sebentar jika hardware webcam baru saja dilepas oleh mode Foto Manual
            if (err && (err.name === 'NotReadableError' || err.name === 'AbortError')) {
                await new Promise(r => setTimeout(r, 500));
                return await navigator.mediaDevices.getUserMedia(constraints);
            }
            throw err;
        }
    }

    async function startCamera(deviceId = null) {
        stopStream();
        camError.style.display = 'none';
        setStatus('scanning', 'Mengaktifkan kamera...');
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setStatus('error', 'Kamera tidak didukung browser');
            camError.textContent = 'Browser ini tidak mendukung akses kamera langsung. Silakan gunakan mode Foto Manual.';
            camError.style.display = 'flex';
            return;
        }
        const constraints = deviceId
            ? { video: { deviceId: { exact: deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false }
            : { video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false };
        try {
            stream = await acquireStream(constraints);
        } catch (err) {
            if (!deviceId) {
                try {
                    stream = await acquireStream({ video: true, audio: false });
                } catch (err2) {
                    setStatus('error', 'Kamera tidak dapat diakses');
                    const reason = (err2 && (err2.name === 'NotAllowedError' || err2.name === 'PermissionDeniedError'))
                        ? 'Izin kamera belum diberikan. Klik ikon kamera di address bar browser lalu pilih Allow, kemudian klik Mulai Kamera.'
                        : 'Kamera sedang dipakai aplikasi/tab lain atau tidak tersedia (' + (err2.message || err2.name) + '). Tutup aplikasi lain atau gunakan mode Foto Manual.';
                    camError.textContent = reason;
                    camError.style.display = 'flex';
                    return;
                }
            } else {
                setStatus('error', 'Gagal mengganti kamera');
                return;
            }
        }
        if (stopped) { stopStream(); return; }
        video.srcObject = stream;
        try { await video.play(); } catch (_) {}
        setStatus('scanning', 'Kamera aktif — dekatkan QR Code ke kotak kuning');

        try {
            const all = await navigator.mediaDevices.enumerateDevices();
            devices = all.filter(d => d.kind === 'videoinput');
            btnSwitch.style.display = devices.length > 1 ? 'inline-block' : 'none';
        } catch (_) {}
    }

    function tryJsQrCanvas(ctx2d, w, h) {
        if (!window.jsQR) return null;
        try {
            const imgData = ctx2d.getImageData(0, 0, w, h);
            const res = window.jsQR(imgData.data, w, h, { inversionAttempts: 'attemptBoth' });
            return (res && res.data) ? res.data : null;
        } catch (_) {
            return null;
        }
    }

    async function scanTick() {
        if (stopped || !scanning || !video || video.readyState < 2 || !video.videoWidth) return;
        tickCount += 1;

        const vw = video.videoWidth;
        const vh = video.videoHeight;

        // 1. Native BarcodeDetector langsung pada elemen video (resolusi penuh)
        if (detector) {
            try {
                const codes = await detector.detect(video);
                if (codes && codes.length > 0 && codes[0].rawValue) {
                    onDetected(codes[0].rawValue);
                    return;
                }
            } catch (_) {}
        }

        // 2. Scan area tengah (kotak reticle) pada resolusi asli kamera — optimal untuk QR 2 cm
        const roiSize = Math.max(160, Math.round(Math.min(vw, vh) * 0.68));
        const rx = Math.max(0, Math.round((vw - roiSize) / 2));
        const ry = Math.max(0, Math.round((vh - roiSize) / 2));
        if (roiCanvas.width !== roiSize || roiCanvas.height !== roiSize) {
            roiCanvas.width = roiSize;
            roiCanvas.height = roiSize;
        }
        roiCtx.drawImage(video, rx, ry, roiSize, roiSize, 0, 0, roiSize, roiSize);

        if (window.jsQR) {
            jsQrLoaded = true;
            const hitRoi = tryJsQrCanvas(roiCtx, roiSize, roiSize);
            if (hitRoi) {
                onDetected(hitRoi);
                return;
            }
            // Setiap 3 siklus, scan seluruh frame penuh jika QR agak di pinggir
            if (tickCount % 3 === 0) {
                if (fullCanvas.width !== vw || fullCanvas.height !== vh) {
                    fullCanvas.width = vw;
                    fullCanvas.height = vh;
                }
                fullCtx.drawImage(video, 0, 0, vw, vh);
                const hitFull = tryJsQrCanvas(fullCtx, vw, vh);
                if (hitFull) {
                    onDetected(hitFull);
                    return;
                }
            }
            return;
        }

        // 3. Fallback OpenCV Python hanya jika jsQR gagal dimuat / offline & tidak ada BarcodeDetector
        if (!detector && (jsQrFailed || tickCount > 18)) {
            const now = Date.now();
            if (now - lastFallbackAt > 2200) {
                lastFallbackAt = now;
                try {
                    const b64 = roiCanvas.toDataURL('image/jpeg', 0.9);
                    setTriggerValue('frame_b64', b64);
                } catch (_) {}
            }
        }
    }

    btnRescan.onclick = () => {
        scanning = true;
        reticle.classList.remove('found');
        btnRescan.style.display = 'none';
        setStatus('scanning', 'Kamera aktif — dekatkan QR Code ke kotak kuning');
        setTriggerValue('rescan', Date.now());
    };

    btnRetry.onclick = () => {
        startCamera(devices[deviceIdx] ? devices[deviceIdx].deviceId : null);
    };

    btnSwitch.onclick = () => {
        if (devices.length < 2) return;
        deviceIdx = (deviceIdx + 1) % devices.length;
        startCamera(devices[deviceIdx].deviceId);
    };

    function cleanup() {
        stopped = true;
        if (scanTimer) {
            clearInterval(scanTimer);
            scanTimer = null;
        }
        stopStream();
        if (window.__infsScannerCleanup === cleanup) {
            window.__infsScannerCleanup = null;
        }
    }
    window.__infsScannerCleanup = cleanup;

    initDetector().then(() => {
        if (!stopped) startCamera();
    });
    scanTimer = setInterval(scanTick, 150);

    return cleanup;
}
"""

_QR_SCANNER_COMPONENT = st.components.v2.component(
    "qr_auto_scanner",
    html=_QR_SCANNER_HTML,
    css=_QR_SCANNER_CSS,
    js=_QR_SCANNER_JS,
)


# ------------------------------------------------------------------ ACADEMIC EDITORIAL CSS
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --navy: #0F3A68;
    --navy-dark: #0A284A;
    --navy-soft: #E1EAF4;
    --gold: #D99B16;
    --gold-bright: #F4B41A;
    --gold-soft: #FEF3C7;
    --bg-canvas: #E2EAF3;
    --bg-surface: #F6F9FC;
    --border: #CFD9E6;
    --border-strong: #B8C7DA;
    --text-main: #1E293B;
    --text-muted: #526277;
    --valid: #15803D;
    --valid-bg: #DCFCE7;
    --warning: #B45309;
    --warning-bg: #FEF3C7;
    --danger: #B91C1C;
    --danger-bg: #FEE2E2;
    --sky: #0369A1;
    --sky-bg: #E0F2FE;
}

.stApp {
    background-color: var(--bg-canvas);
    background-image: linear-gradient(180deg, #D8E3F0 0%, #E2EAF3 340px, #DCE6F2 100%);
    color: var(--text-main);
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}
html, body, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp select {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}
code, pre, .stCode, .mono {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Hide Streamlit "Press Enter to submit form / apply" hints */
[data-testid="InputInstructions"] {
    display: none !important;
}

/* Top Streamlit bar — clean, unobtrusive, non-overlapping */
[data-testid="stHeader"] {
    background: #F4F7FB;
    border-bottom: 1px solid var(--border);
}
.block-container {
    max-width: 1200px;
    padding-top: 4.1rem !important;
    padding-bottom: 1.75rem;
}

/* Sidebar Hamburger Navigation */
section[data-testid="stSidebar"] {
    background-color: #F4F7FB;
    border-right: 1px solid var(--border);
}
.nav-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding-bottom: 0.85rem;
    margin-bottom: 0.75rem;
    border-bottom: 1px solid var(--border);
}
.nav-brand-mark {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: var(--navy);
    border: 2px solid var(--gold-bright);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.nav-brand-title {
    font-weight: 800;
    font-size: 1.02rem;
    color: var(--navy);
    line-height: 1.2;
}
.nav-brand-sub {
    font-size: 0.75rem;
    color: var(--text-muted);
}
.nav-label {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-muted);
    margin-bottom: 0.35rem;
}

/* Style Sidebar Radio as Clean Menu List (Streamlit 1.68 React-Aria DOM) */
section[data-testid="stSidebar"] div[data-testid="stRadio"],
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] {
    width: 100% !important;
    align-items: stretch !important;
    gap: 0.45rem;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] > div {
    width: 100% !important;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"] {
    background: #E8EEF5;
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.62rem 0.9rem !important;
    margin: 0 !important;
    width: 100% !important;
    box-sizing: border-box !important;
    display: flex !important;
    align-items: center;
    transition: background-color 0.15s ease, border-color 0.15s ease;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] label[data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]) {
    display: none !important;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:hover {
    background: #DCE6F2;
    border-color: var(--border-strong);
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"][data-selected="true"],
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:has(input:checked) {
    background: var(--navy) !important;
    border-color: var(--navy) !important;
    box-shadow: 0 3px 10px rgba(15, 58, 104, 0.2);
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"] p {
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    color: var(--text-main) !important;
    margin: 0 !important;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"][data-selected="true"] p,
section[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:has(input:checked) p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

/* Institutional Top Masthead */
.inst-header {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-top: 4px solid var(--navy);
    border-radius: 14px;
    padding: 1.35rem 1.75rem;
    margin-bottom: 1.25rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
    box-shadow: 0 4px 16px rgba(15, 58, 104, 0.06);
}
.inst-brand {
    display: flex;
    align-items: center;
    gap: 1rem;
}
.inst-logo {
    width: 52px;
    height: 52px;
    border-radius: 12px;
    background: var(--navy);
    border: 2px solid var(--gold-bright);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.inst-kicker {
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--navy);
    margin-bottom: 0.2rem;
    line-height: 1.35;
}
.inst-title {
    font-size: 1.6rem;
    font-weight: 800;
    margin: 0;
    letter-spacing: -0.02em;
    color: var(--navy);
    line-height: 1.2;
}
.inst-title span {
    color: #C48208;
}
.inst-sub {
    font-size: 0.86rem;
    color: var(--text-muted);
    margin-top: 0.25rem;
    line-height: 1.45;
}

/* Section Header Banner (Reference Style: Number Pill + Navy Title) */
.section-banner {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.15rem 1.5rem;
    margin-bottom: 1.2rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 1rem;
    box-shadow: 0 2px 10px rgba(15, 58, 104, 0.05);
}
.section-num {
    display: inline-block;
    background: var(--navy);
    color: #FFFFFF;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    padding: 0.2rem 0.65rem;
    border-radius: 6px;
    margin-bottom: 0.4rem;
}
.section-num b {
    color: var(--gold-bright);
    margin-right: 0.35rem;
}
.panel-title {
    font-size: 1.22rem;
    font-weight: 800;
    color: var(--navy);
    margin: 0 0 0.2rem 0;
    letter-spacing: -0.015em;
}
.panel-desc {
    font-size: 0.85rem;
    color: var(--text-muted);
    margin: 0;
    line-height: 1.45;
}
.panel-steps {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
}
.step-pill {
    background: #EDF2F8;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.32rem 0.72rem;
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-main);
}
.step-pill b {
    color: var(--navy);
}

/* Bordered Cards (Targeted reliably via st-key-card_*) */
div[class*="st-key-card_"] {
    background-color: #F8FAFD !important;
    border: 1px solid #C5D3E3 !important;
    border-radius: 14px !important;
    padding: 1.15rem 1.3rem !important;
    box-shadow: 0 3px 12px rgba(15, 58, 104, 0.06) !important;
}
/* Autentikasi Kaprodi: warna agak redup & timbul (elevated card) */
div[class*="st-key-card_admin_login"] {
    background: linear-gradient(180deg, #DCE6F2 0%, #CFDCEB 100%) !important;
    border: 1px solid #9FB5CE !important;
    border-top: 4px solid var(--navy) !important;
    border-radius: 16px !important;
    padding: 1.55rem 1.7rem !important;
    box-shadow:
        0 18px 36px rgba(15, 58, 104, 0.18),
        0 6px 14px rgba(15, 58, 104, 0.10),
        inset 0 1px 0 rgba(255, 255, 255, 0.75) !important;
}
[data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
}

/* Metric Cards (Admin Dashboard) */
.bento-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 1rem;
    margin-bottom: 1.25rem;
}
.bento-card {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.15rem 1.25rem;
    box-shadow: 0 2px 10px rgba(15, 58, 104, 0.05);
}
.bento-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.65rem;
}
.bento-icon {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.1rem;
}
.bento-tag {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    padding: 0.2rem 0.55rem;
    border-radius: 6px;
}
.bento-label {
    font-size: 0.8rem;
    color: var(--text-muted);
    font-weight: 600;
}
.bento-value {
    font-size: 1.75rem;
    font-weight: 800;
    color: var(--navy);
    margin-top: 0.15rem;
    font-variant-numeric: tabular-nums;
}

.card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.7rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid #E2E9F2;
}
.card-header h3 {
    font-size: 1.02rem;
    font-weight: 800;
    margin: 0;
    color: var(--navy);
}

/* Badges */
.badge {
    display: inline-flex;
    align-items: center;
    gap: 0.28rem;
    padding: 0.22rem 0.65rem;
    border-radius: 6px;
    font-size: 0.72rem;
    font-weight: 700;
    line-height: 1.25;
    white-space: nowrap;
    flex-shrink: 0;
}
.badge-valid { background: var(--valid-bg); color: var(--valid); }
.badge-pending { background: var(--warning-bg); color: var(--warning); }
.badge-tampered { background: var(--danger-bg); color: var(--danger); }
.badge-info { background: var(--navy-soft); color: var(--navy); }
.badge-sky { background: var(--sky-bg); color: var(--sky); }
.badge-muted { background: #E7EDF5; color: var(--text-muted); }

/* Verification Banners */
.verify-banner {
    border-radius: 12px;
    padding: 0.95rem 1.2rem;
    margin: 0.75rem 0 1rem 0;
    display: flex;
    align-items: flex-start;
    gap: 0.85rem;
    border: 1px solid transparent;
}
.verify-banner.valid {
    background: var(--valid-bg);
    border-color: #86EFAC;
    color: #14532D;
}
.verify-banner.warning {
    background: var(--warning-bg);
    border-color: #FCD34D;
    color: #78350F;
}
.verify-banner.tampered {
    background: var(--danger-bg);
    border-color: #FCA5A5;
    color: #7F1D1D;
}
.verify-icon { font-size: 1.3rem; line-height: 1; margin-top: 0.05rem; }
.verify-title { font-weight: 800; font-size: 0.95rem; margin-bottom: 0.15rem; }
.verify-msg { font-size: 0.85rem; line-height: 1.45; }

/* Forensic Cards */
.forensic-card {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.1rem 1.25rem;
    box-shadow: 0 2px 10px rgba(15, 58, 104, 0.05);
    height: 100%;
}
.forensic-card.is-valid { border-top: 4px solid #16A34A; }
.forensic-card.is-warning { border-top: 4px solid #D97706; }
.forensic-card.is-tampered { border-top: 4px solid #DC2626; }
.forensic-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--navy);
    margin-bottom: 0.55rem;
}
.forensic-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
    padding: 0.35rem 0;
    font-size: 0.85rem;
    border-bottom: 1px dashed var(--border);
}
.forensic-row:last-child { border-bottom: none; }
.forensic-row span { color: var(--text-muted); }
.forensic-hash {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    background: #EBF0F7;
    padding: 0.65rem 0.8rem;
    border-radius: 8px;
    word-break: break-all;
    color: var(--navy);
    border: 1px solid var(--border);
}

/* Empty & Feature Info */
.empty-state {
    background: var(--bg-surface);
    border: 1.5px dashed var(--border-strong);
    border-radius: 14px;
    padding: 2rem 1.5rem;
    text-align: center;
    color: var(--text-muted);
}
.empty-state .empty-ico { font-size: 2rem; margin-bottom: 0.45rem; }
.empty-state .empty-title { font-weight: 700; color: var(--navy); font-size: 0.96rem; margin-bottom: 0.2rem; }
.info-feature {
    display: flex;
    gap: 0.75rem;
    align-items: flex-start;
    padding: 0.7rem 0.85rem;
    background: #EEF3F9;
    border: 1px solid var(--border);
    border-radius: 10px;
    margin-bottom: 0.6rem;
}
.info-feature-ico {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    background: var(--navy);
    color: var(--gold-bright);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    font-size: 0.95rem;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem !important;
    background: #DCE5F0 !important;
    padding: 0.38rem !important;
    border-radius: 12px !important;
    border: 1px solid var(--border) !important;
    width: fit-content !important;
    max-width: 100% !important;
    flex-wrap: wrap !important;
}
.stTabs [data-baseweb="tab"] {
    height: auto !important;
    border-radius: 9px !important;
    padding: 0.55rem 1.15rem !important;
    margin: 0 !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: var(--text-muted) !important;
    background: transparent !important;
    border: none !important;
    transition: background-color 0.15s ease, color 0.15s ease !important;
}
.stTabs [data-baseweb="tab"]:hover {
    background: rgba(255, 255, 255, 0.55) !important;
    color: var(--navy) !important;
}
.stTabs [data-baseweb="tab"] p {
    margin: 0 !important;
    background: transparent !important;
    font-size: 0.86rem !important;
    font-weight: inherit !important;
    line-height: 1.35 !important;
}
.stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: var(--navy) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    box-shadow: 0 3px 10px rgba(15, 58, 104, 0.22) !important;
}
.stTabs [data-baseweb="tab"][aria-selected="true"] p {
    color: #FFFFFF !important;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}

/* Verifier & Camera Mode Radio in Main Area */
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] {
    background: #EDF2F8;
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.32rem;
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] > div {
    flex: 1 1 auto;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"] {
    background: transparent;
    border-radius: 8px;
    padding: 0.48rem 0.9rem !important;
    margin: 0 !important;
    width: 100%;
    display: flex !important;
    justify-content: center;
    transition: background-color 0.15s ease;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] label[data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]) {
    display: none !important;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"] p {
    margin: 0 !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    color: var(--text-main) !important;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:hover {
    background: #E1EAF4;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"][data-selected="true"],
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:has(input:checked) {
    background: var(--navy) !important;
}
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"][data-selected="true"] p,
div[data-testid="stMainBlockContainer"] div[data-testid="stRadio"] div[role="radiogroup"] label[data-testid="stRadioOption"]:has(input:checked) p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

/* Inputs & Uploader (Single clean BaseWeb border, no double border) */
[data-testid="stFileUploaderDropzone"] {
    background-color: #EDF2F8;
    border: 1.5px dashed var(--border-strong);
    border-radius: 12px;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--navy);
    background-color: #E3ECF6;
}
[data-baseweb="input"],
[data-baseweb="base-input"],
[data-baseweb="textarea"],
[data-baseweb="select"] > div {
    border-radius: 10px !important;
    background-color: #FFFFFF !important;
    border-color: var(--border) !important;
    box-shadow: none !important;
}
[data-baseweb="input"]:focus-within,
[data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within {
    border-color: var(--navy) !important;
    box-shadow: 0 0 0 2px rgba(15, 58, 104, 0.14) !important;
}
.stTextInput input, .stTextArea textarea {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: var(--text-main) !important;
}

/* Buttons */
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
    background: var(--navy);
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    padding: 0.55rem 1.25rem;
    box-shadow: 0 3px 10px rgba(15, 58, 104, 0.2);
}
.stButton > button[kind="primary"] p,
.stFormSubmitButton > button[kind="primary"] p,
.stDownloadButton > button[kind="primary"] p {
    color: #FFFFFF !important;
    margin: 0 !important;
}
.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover {
    background: var(--navy-dark);
}
.stButton > button:not([kind="primary"]),
.stDownloadButton > button:not([kind="primary"]) {
    border-radius: 10px;
    font-weight: 600;
    background: #FFFFFF;
    color: var(--navy);
    border: 1px solid var(--border);
}
.stButton > button:not([kind="primary"]) p,
.stDownloadButton > button:not([kind="primary"]) p {
    color: var(--navy) !important;
    margin: 0 !important;
}
.stButton > button:not([kind="primary"]):hover,
.stDownloadButton > button:not([kind="primary"]):hover {
    background: #EDF2F8;
    border-color: var(--navy);
}

.qr-frame {
    background: #FFFFFF;
    padding: 10px;
    border-radius: 12px;
    display: inline-block;
    border: 1px solid var(--border);
    box-shadow: 0 2px 8px rgba(15, 58, 104, 0.08);
}

/* Institutional Deep Navy Footer Band (Balanced compact 2-row layout) */
.app-footer {
    margin-top: 2rem;
    background: linear-gradient(135deg, #0F3A68 0%, #0B2B4E 100%);
    color: #CBD5E1;
    border-radius: 14px;
    padding: 1.15rem 1.65rem 0.95rem 1.65rem;
    border-bottom: 3px solid var(--gold-bright);
    box-shadow: 0 4px 16px rgba(15, 58, 104, 0.12);
}
.footer-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.85rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.14);
}
.footer-brand-title {
    font-size: 0.98rem;
    font-weight: 800;
    color: #FFFFFF;
    margin-bottom: 0.15rem;
}
.footer-brand-title span {
    color: var(--gold-bright);
}
.footer-text {
    font-size: 0.79rem;
    line-height: 1.4;
    color: #CBD5E1;
    margin: 0;
}
.footer-specs {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.45rem;
}
.footer-spec-chip {
    background: rgba(255, 255, 255, 0.1);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #F1F5F9;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.24rem 0.6rem;
    border-radius: 6px;
}
.footer-bottom {
    padding-top: 0.65rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.6rem;
    font-size: 0.75rem;
    color: #94A3B8;
}
.app-footer code {
    background: rgba(255, 255, 255, 0.12);
    color: var(--gold-bright);
    padding: 0.12rem 0.42rem;
    border-radius: 5px;
    font-size: 0.73rem;
}

/* Responsive */
@media (max-width: 900px) {
    .bento-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 768px) {
    .block-container {
        padding-top: 3.75rem !important;
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }
    .inst-header { padding: 1.1rem 1.2rem; }
    .inst-title { font-size: 1.3rem; }
}
@media (max-width: 480px) {
    .bento-grid { grid-template-columns: 1fr; }
}
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ DATA & NAVIGATION STATE
keys = km.list_keys(KEYS_DIR)
stats = letter_store.get_dashboard_stats()

MODES = [
    "🎓 Portal Mahasiswa",
    "🛡️ Admin / Kaprodi",
    "✍️ Standalone Signer",
    "🔍 Verifikator Publik",
]
qp_doc_id = st.query_params.get("doc_id")
default_mode_idx = 3 if qp_doc_id else 0

shield_svg = (
    '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#F4B41A" stroke-width="2.1" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
    '<path d="m9 12 2 2 4-4" stroke="#FFFFFF"/></svg>'
)

with st.sidebar:
    st.markdown(
        f"""
        <div class="nav-brand">
          <div class="nav-brand-mark">{shield_svg}</div>
          <div>
            <div class="nav-brand-title">InforSigned</div>
            <div class="nav-brand-sub">Informatika &bull; UPGRIS</div>
          </div>
        </div>
        <div class="nav-label">Menu Navigasi</div>
        """,
        unsafe_allow_html=True,
    )
    active_mode = st.radio("Menu Navigasi", MODES, index=default_mode_idx, label_visibility="collapsed")

# Top Institutional Masthead (Clean, Unclipped, No Status Pills)
st.markdown(
    f"""
    <div class="inst-header">
      <div class="inst-brand">
        <div class="inst-logo">{shield_svg}</div>
        <div>
          <div class="inst-kicker">Universitas PGRI Semarang &bull; Program Studi Informatika</div>
          <h1 class="inst-title">InforSigned</h1>
          <div class="inst-sub">Sistem Administrasi Surat &amp; Tanda Tangan Digital Multi-Format</div>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def _render_banner(kind: str, title: str, message: str) -> None:
    icons = {"valid": "✅", "warning": "⚠️", "tampered": "🚨"}
    st.markdown(
        f"""
        <div class="verify-banner {kind}">
          <div class="verify-icon">{icons.get(kind, 'ℹ️')}</div>
          <div>
            <div class="verify-title">{_esc(title)}</div>
            <div class="verify-msg">{_esc(message)}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _decode_qr_camera_photo(image_bytes: bytes) -> str | None:
    """Multi-pass decoder untuk tangkapan kamera (full, center ROI, CLAHE, sharpen)."""
    text = media_processor.decode_qr_from_image_bytes(image_bytes)
    if text:
        return text
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if img is None or img.size == 0:
        return None
    h, w = img.shape
    crops = [
        img[int(h * 0.15):int(h * 0.85), int(w * 0.15):int(w * 0.85)],
        img[int(h * 0.25):int(h * 0.75), int(w * 0.25):int(w * 0.75)],
        img,
    ]
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
    for crop in crops:
        if crop.size == 0:
            continue
        for variant in (crop, clahe.apply(crop), cv2.filter2D(crop, -1, kernel)):
            hit = qr_handler.decode_qr(variant)
            if hit:
                return hit
            up = cv2.resize(variant, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
            hit = qr_handler.decode_qr(up)
            if hit:
                return hit
            adap = cv2.adaptiveThreshold(up, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 5)
            hit = qr_handler.decode_qr(adap)
            if hit:
                return hit
    return None


def _render_qr_verification_result(qr_text: str, pub, uploaded_bytes: bytes | None = None) -> None:
    """Jalankan verifikasi payload QR terhadap arsip Supabase dan tampilkan hasilnya."""
    r = workflow.verify_qr_payload_with_supabase(qr_text, pub, uploaded_bytes=uploaded_bytes)
    if r["status"] == "VALID":
        _render_banner("valid", "VALID — Tanda Tangan Terverifikasi", r["message"])
        _render_original_preview(r["record"])
    elif r["status"] in ("KEY_MISMATCH", "NO_DOC_ID", "NOT_FOUND"):
        _render_banner("warning", f"PERINGATAN ({r['status']})", r["message"])
        if r.get("record"):
            _render_original_preview(r["record"])
    else:
        _render_banner("tampered", "INVALID / GAGAL VERIFIKASI", r["message"])


def _render_original_preview(record: dict, key_prefix: str = "card_orig") -> None:
    """Tampilkan pratinjau file asli dari Supabase untuk perbandingan manual."""
    orig = record["original_bytes"]
    ftype = record["file_type"].lower()
    with st.container(border=True, key=f"{key_prefix}_{record.get('doc_id', 'preview')}"):
        c_head, c_dl = st.columns([3, 1.2], vertical_alignment="center")
        with c_head:
            st.markdown(f"**📄 File Asli Arsip: `{_esc(record['filename'])}`**")
            st.caption(
                f"Penanda tangan: **{record['signer']}** | Waktu: {record['timestamp']} | "
                f"SHA-256: `{record['digest'][:16]}…`"
            )
        with c_dl:
            st.download_button(
                "⬇️ Unduh File Asli",
                orig,
                file_name=record["filename"],
                mime=record["mime_type"],
                width="stretch",
            )
        if ftype in ("png", "jpg", "jpeg"):
            st.image(orig, width="stretch")
        elif ftype == "pdf":
            doc = fitz.open(stream=orig, filetype="pdf")
            for i, page in enumerate(doc):
                pix = page.get_pixmap(dpi=150)
                st.image(pix.tobytes("png"), caption=f"Halaman {i + 1}/{doc.page_count}", width="stretch")
        elif ftype == "docx":
            st.text_area("Isi teks dokumen DOCX asli:", media_processor.extract_docx_text(orig), height=280)


# ==================================================================
# 1. PORTAL MAHASISWA
# ==================================================================
if active_mode == "🎓 Portal Mahasiswa":
    st.markdown(
        """
        <div class="section-banner">
          <div>
            <div class="section-num"><b>01</b> LAYANAN MAHASISWA</div>
            <div class="panel-title">Portal Pengajuan Surat Mahasiswa</div>
            <div class="panel-desc">Ajukan Surat Pengantar Magang, Rekomendasi PKM, atau Pengajuan KKN dan unduh PDF resmi bertanda tangan digital.</div>
          </div>
          <div class="panel-steps">
            <span class="step-pill"><b>1.</b> Isi Formulir</span>
            <span class="step-pill"><b>2.</b> TTD Kaprodi</span>
            <span class="step-pill"><b>3.</b> Unduh PDF + QR</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    col_form, col_list = st.columns([1.05, 1], gap="large")

    with col_form:
        with st.container(border=True, key="card_student_form"):
            st.markdown(
                '<div class="card-header"><h3>📝 Formulir Pengajuan Surat</h3>'
                '<span class="badge badge-info">Otomatisasi PDF</span></div>',
                unsafe_allow_html=True,
            )
            ltype = st.selectbox("Jenis Surat", ["MAGANG", "PKM", "KKN"])
            with st.form("student_request_form", clear_on_submit=True, border=False):
                c_n1, c_n2 = st.columns([1.4, 1])
                s_name = c_n1.text_input("Nama Lengkap Mahasiswa", placeholder="mis. Andi Pratama")
                s_nim = c_n2.text_input("NIM", placeholder="mis. 21670001")
                extra_payload: dict = {"student_name": "", "student_nim": ""}
                if ltype == "MAGANG":
                    company = st.text_input("Perusahaan / Instansi Tujuan", placeholder="PT Telkom Indonesia")
                    company_addr = st.text_input("Alamat Instansi", placeholder="Jl. Pahlawan No. 10, Semarang")
                    period = st.text_input("Periode Magang", placeholder="1 Juli – 30 September 2026")
                    extra_payload.update({"company": company, "company_address": company_addr, "period": period})
                elif ltype == "PKM":
                    c_p1, c_p2 = st.columns([1.3, 1])
                    members = c_p1.text_input("Anggota Tim", placeholder="Budi, Citra")
                    scheme = c_p2.selectbox("Skema PKM", ["PKM-KC", "PKM-RE", "PKM-PM", "PKM-K", "PKM-KI"])
                    title = st.text_input("Judul Proposal PKM", placeholder="Sistem Deteksi Dini...")
                    extra_payload.update({"members": members, "scheme": scheme, "title": title})
                else:
                    location = st.text_input("Lokasi / Desa Penempatan", placeholder="Desa Sukamaju, Kab. Semarang")
                    period = st.text_input("Periode KKN", placeholder="Agustus – September 2026")
                    extra_payload.update({"location": location, "period": period})

                submitted = st.form_submit_button("Kirim Pengajuan", type="primary", width="stretch")
                if submitted:
                    if not s_name.strip() or not s_nim.strip():
                        st.error("Nama dan NIM wajib diisi.")
                    else:
                        extra_payload["student_name"] = s_name.strip()
                        extra_payload["student_nim"] = s_nim.strip()
                        req = letter_store.create_request(ltype, s_name, s_nim, extra_payload)
                        st.success(f"Pengajuan **{ltype}** berhasil dikirim (ID: `{req['id']}`). Menunggu persetujuan Kaprodi.")
                        st.rerun()

    with col_list:
        reqs = letter_store.list_requests()
        st.markdown(
            f'<div class="card-header"><h3>📬 Status Pengajuan Terbaru</h3>'
            f'<span class="badge badge-muted">{len(reqs)} Total</span></div>',
            unsafe_allow_html=True,
        )
        if not reqs:
            st.markdown(
                """
                <div class="empty-state">
                  <div class="empty-ico">📭</div>
                  <div class="empty-title">Belum Ada Pengajuan Surat</div>
                  <div>Ajukan surat pertama Anda melalui formulir di sebelah kiri.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        for r in reqs[:10]:
            status = r["status"]
            badge_cls = "badge-valid" if status == "APPROVED" else ("badge-tampered" if status == "REJECTED" else "badge-pending")
            status_lbl = "DISETUJUI" if status == "APPROVED" else ("DITOLAK" if status == "REJECTED" else "MENUNGGU")
            created_date = (r.get("created_at") or "")[:10]
            with st.container(border=True, key=f"card_req_{r['id']}"):
                st.markdown(
                    f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;'>"
                    f"<div><strong>{_esc(r['student_name'])}</strong> <code style='font-size:0.78rem;'>{_esc(r['student_nim'])}</code></div>"
                    f"<div><span class='badge badge-sky'>{_esc(r['letter_type'])}</span> "
                    f"<span class='badge {badge_cls}'>{status_lbl}</span></div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                meta_parts = []
                if r.get("letter_number"):
                    meta_parts.append(f"Nomor Surat: `{r['letter_number']}`")
                if created_date:
                    meta_parts.append(f"Diajukan: {created_date}")
                if meta_parts:
                    st.caption(" · ".join(meta_parts))
                if status == "APPROVED" and r.get("signed_pdf_b64"):
                    pdf_bytes = base64.b64decode(r["signed_pdf_b64"])
                    st.download_button(
                        "⬇️ Unduh PDF Bertanda Tangan",
                        pdf_bytes,
                        file_name=f"{r['letter_type']}_{r['student_nim']}_signed.pdf",
                        mime="application/pdf",
                        key=f"dl_req_{r['id']}",
                        width="stretch",
                    )
                elif status == "REJECTED" and r.get("reviewer_note"):
                    st.caption(f"Catatan: {r['reviewer_note']}")


# ==================================================================
# 2. ADMIN / KAPRODI
# ==================================================================
elif active_mode == "🛡️ Admin / Kaprodi":
    st.markdown(
        """
        <div class="section-banner">
          <div>
            <div class="section-num"><b>02</b> OTORISASI KAPRODI</div>
            <div class="panel-title">Panel Admin / Kaprodi</div>
            <div class="panel-desc">Kelola kunci ECDSA Prodi, setujui pengajuan mahasiswa (auto-generate PDF &amp; sign), serta buat Surat Keluar Prodi.</div>
          </div>
          <div class="panel-steps">
            <span class="step-pill"><b>Otorisasi</b> PIN Kaprodi</span>
            <span class="step-pill"><b>Kunci</b> ECDSA-P256</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.get("admin_auth"):
        _, col_login, _ = st.columns([1, 1.35, 1])
        with col_login:
            with st.container(border=True, key="card_admin_login"):
                st.markdown(
                    """
                    <div style="text-align:center;padding:0.45rem 0 0.8rem 0;">
                      <div style="width:50px;height:50px;border-radius:12px;background:#0F3A68;color:#F4B41A;
                                  display:inline-flex;align-items:center;justify-content:center;font-size:1.35rem;margin-bottom:0.55rem;">🔐</div>
                      <div style="font-weight:800;font-size:1.08rem;color:#0F3A68;">Autentikasi Kaprodi / Admin</div>
                      <div style="font-size:0.83rem;color:#526277;margin-top:0.2rem;">Masukkan PIN otorisasi untuk menandatangani dokumen resmi</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                with st.form("admin_login", border=False):
                    pin = st.text_input("Masukkan PIN Admin / Kaprodi (default: admin123)", type="password")
                    if st.form_submit_button("Masuk ke Panel Admin", type="primary", width="stretch"):
                        expected_pin = st.secrets.get("ADMIN_PIN", "admin123") if hasattr(st, "secrets") else "admin123"
                        if pin == expected_pin:
                            st.session_state["admin_auth"] = True
                            st.rerun()
                        else:
                            st.error("PIN salah.")
    else:
        c_sess, c_out = st.columns([4, 1], vertical_alignment="center")
        c_sess.markdown(
            "<span class='badge badge-valid'>● Sesi Kaprodi Aktif</span> "
            "<span style='font-size:0.82rem;color:#526277;margin-left:0.4rem;'>Siap menandatangani surat &amp; mengelola kunci</span>",
            unsafe_allow_html=True,
        )
        if c_out.button("🔒 Keluar Sesi Admin", width="stretch"):
            st.session_state["admin_auth"] = False
            st.rerun()

        st.markdown(f"""
        <div class="bento-grid" style="margin-top:0.65rem;">
          <div class="bento-card">
            <div class="bento-top">
              <div class="bento-icon" style="background:#E1EAF4;color:#0F3A68;">📄</div>
              <span class="bento-tag" style="background:#E1EAF4;color:#0F3A68;">ARSIP</span>
            </div>
            <div class="bento-label">Total Pengajuan</div>
            <div class="bento-value">{stats['total']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-top">
              <div class="bento-icon" style="background:#FEF3C7;color:#B45309;">⏳</div>
              <span class="bento-tag" style="background:#FEF3C7;color:#B45309;">ANTRIAN</span>
            </div>
            <div class="bento-label">Menunggu TTD</div>
            <div class="bento-value">{stats['pending']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-top">
              <div class="bento-icon" style="background:#DCFCE7;color:#15803D;">✅</div>
              <span class="bento-tag" style="background:#DCFCE7;color:#15803D;">SAH</span>
            </div>
            <div class="bento-label">Disetujui &amp; Sah</div>
            <div class="bento-value">{stats['approved']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-top">
              <div class="bento-icon" style="background:#FEE2E2;color:#B91C1C;">🛡️</div>
              <span class="bento-tag" style="background:#FEE2E2;color:#B91C1C;">DITOLAK</span>
            </div>
            <div class="bento-label">Ditolak</div>
            <div class="bento-value">{stats['rejected']}</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        tab_review, tab_keluar, tab_keys = st.tabs([
            "📥 Tinjau Pengajuan Mahasiswa",
            "📝 Buat Surat Keluar Prodi",
            "🔑 Manajemen Kunci ECDSA",
        ])

        with tab_review:
            pending_reqs = letter_store.list_requests(status="PENDING")
            priv_names = [k["name"] for k in keys if k["has_private"]]
            if not priv_names:
                st.warning("Belum ada kunci privat. Buat kunci terlebih dahulu di tab **Manajemen Kunci ECDSA**.")
            if not pending_reqs:
                st.markdown(
                    """
                    <div class="empty-state" style="margin-top:0.5rem;">
                      <div class="empty-ico">🎉</div>
                      <div class="empty-title">Semua Pengajuan Sudah Diproses</div>
                      <div>Tidak ada pengajuan mahasiswa yang menunggu tanda tangan saat ini.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                with st.container(border=True, key="card_adm_signer_cfg"):
                    st.markdown("**⚙️ Konfigurasi Penanda Tangan**")
                    if priv_names:
                        cfg1, cfg2, cfg3 = st.columns([1, 1, 1.3], vertical_alignment="bottom")
                        sel_key = cfg1.selectbox("Pilih kunci privat penanda tangan", priv_names, key="adm_key")
                        adm_pw = cfg2.text_input("Passphrase kunci privat (opsional)", type="password", key="adm_pw")
                        adm_signer = cfg3.text_input("Nama Kaprodi / Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.", key="adm_signer")
                    else:
                        sel_key = None
                        cfg2, cfg3 = st.columns([1, 1.2], vertical_alignment="bottom")
                        adm_pw = cfg2.text_input("Passphrase kunci privat (opsional)", type="password", key="adm_pw")
                        adm_signer = cfg3.text_input("Nama Kaprodi / Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.", key="adm_signer")

                for r in pending_reqs:
                    with st.container(border=True, key=f"card_pend_{r['id']}"):
                        st.markdown(
                            f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.45rem;'>"
                            f"<div><strong>{_esc(r['student_name'])}</strong> <code>{_esc(r['student_nim'])}</code></div>"
                            f"<div><span class='badge badge-info'>{_esc(r['letter_type'])}</span> "
                            f"<span class='badge badge-pending'>MENUNGGU TTD</span></div>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                        st.json(r["payload"], expanded=False)
                        c1, c2 = st.columns(2)
                        if c1.button("✅ Setujui & Tanda Tangani", key=f"app_{r['id']}", type="primary", disabled=not priv_names, width="stretch"):
                            try:
                                pem = km.key_paths(sel_key, KEYS_DIR)[0].read_bytes()
                                priv_key = km.load_private_key(pem, adm_pw or None)
                                lnum = letter_store.generate_letter_number(r["letter_type"])
                                raw_pdf = doc_generator.generate_official_pdf(
                                    r["letter_type"], lnum, r["payload"], signer_name=adm_signer
                                )
                                res = workflow.sign_any_file(raw_pdf, f"{r['letter_type']}_{r['student_nim']}.pdf", priv_key, adm_signer)
                                letter_store.update_request(r["id"], {
                                    "status": "APPROVED",
                                    "letter_number": lnum,
                                    "signed_doc_id": res["doc_id"],
                                    "signed_pdf_b64": base64.b64encode(res["signed_bytes"]).decode("ascii"),
                                })
                                st.success(f"Disetujui! Nomor Surat: `{lnum}`")
                                st.rerun()
                            except (KeyManagerError, PdfError, ValueError) as e:
                                st.error(str(e))
                        if c2.button("❌ Tolak", key=f"rej_{r['id']}", width="stretch"):
                            letter_store.update_request(r["id"], {"status": "REJECTED", "reviewer_note": "Ditolak oleh Kaprodi"})
                            st.rerun()

        with tab_keluar:
            priv_names = [k["name"] for k in keys if k["has_private"]]
            with st.container(border=True, key="card_surat_keluar"):
                st.markdown(
                    '<div class="card-header"><h3>📝 Draft Surat Keluar Resmi Prodi</h3>'
                    '<span class="badge badge-info">Auto-Numbering</span></div>',
                    unsafe_allow_html=True,
                )
                with st.form("surat_keluar_form", border=False):
                    sk_c1, sk_c2 = st.columns(2)
                    sk_recipient = sk_c1.text_input("Tujuan Surat", placeholder="Yth. Dekan Fakultas Teknik dan Informatika")
                    sk_perihal = sk_c2.text_input("Perihal", placeholder="Permohonan Peminjaman Ruang Lab")
                    sk_body = st.text_area("Isi Surat", height=150)
                    if priv_names:
                        sk_k1, sk_k2, sk_k3 = st.columns([1, 1, 1.3], vertical_alignment="bottom")
                        sk_key = sk_k1.selectbox("Kunci Privat", priv_names)
                        sk_pw = sk_k2.text_input("Passphrase (opsional)", type="password")
                        sk_signer = sk_k3.text_input("Nama Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.")
                    else:
                        sk_key = None
                        sk_k2, sk_k3 = st.columns([1, 1.2], vertical_alignment="bottom")
                        sk_pw = sk_k2.text_input("Passphrase (opsional)", type="password")
                        sk_signer = sk_k3.text_input("Nama Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.")
                    if st.form_submit_button("Generate & Tanda Tangani Surat Keluar", type="primary", width="stretch"):
                        try:
                            if not sk_key:
                                raise KeyManagerError("Buat kunci privat terlebih dahulu.")
                            pem = km.key_paths(sk_key, KEYS_DIR)[0].read_bytes()
                            priv_key = km.load_private_key(pem, sk_pw or None)
                            lnum = letter_store.generate_letter_number("SURAT_KELUAR")
                            raw_pdf = doc_generator.generate_official_pdf(
                                "SURAT_KELUAR",
                                lnum,
                                {"recipient": sk_recipient, "perihal": sk_perihal, "body": sk_body},
                                signer_name=sk_signer,
                            )
                            res = workflow.sign_any_file(raw_pdf, f"Surat_Keluar_{lnum.replace('/', '_')}.pdf", priv_key, sk_signer)
                            st.session_state["surat_keluar_res"] = (lnum, res)
                        except (KeyManagerError, PdfError, ValueError) as e:
                            st.error(str(e))
            if "surat_keluar_res" in st.session_state:
                lnum, res = st.session_state["surat_keluar_res"]
                with st.container(border=True, key="card_surat_keluar_res"):
                    st.success(f"Surat Keluar `{lnum}` berhasil dibuat & ditandatangani.")
                    st.download_button(
                        "⬇️ Unduh Surat Keluar (PDF)",
                        res["signed_bytes"],
                        file_name=f"Surat_Keluar_{lnum.replace('/', '_')}.pdf",
                        mime="application/pdf",
                        type="primary",
                        width="stretch",
                    )

        with tab_keys:
            col_kgen, col_klist = st.columns([1, 1.15], gap="large")
            with col_kgen:
                with st.container(border=True, key="card_keygen"):
                    st.markdown(
                        '<div class="card-header"><h3>➕ Buat Pasangan Kunci Baru</h3>'
                        '<span class="badge badge-info">SECP256R1</span></div>',
                        unsafe_allow_html=True,
                    )
                    with st.form("keygen", border=False):
                        name = st.text_input("Nama kunci", placeholder="mis. kaprodi_ti", max_chars=32)
                        pw1 = st.text_input("Passphrase kunci privat (opsional, min. 6 karakter)", type="password")
                        pw2 = st.text_input("Ulangi passphrase", type="password")
                        if st.form_submit_button("Buat Pasangan Kunci ECDSA", type="primary", width="stretch"):
                            try:
                                if pw1 != pw2:
                                    raise KeyManagerError("Passphrase tidak sama.")
                                km.save_keypair(name.strip(), km.generate_keypair(), pw1 or None, KEYS_DIR)
                                st.success(f"Kunci '{name.strip()}' dibuat di folder keys/.")
                                st.rerun()
                            except KeyManagerError as e:
                                st.error(str(e))

            with col_klist:
                st.markdown(
                    f'<div class="card-header"><h3>🗝️ Daftar Kunci Tersimpan</h3>'
                    f'<span class="badge badge-muted">{len(keys)} Kunci</span></div>',
                    unsafe_allow_html=True,
                )
                if not keys:
                    st.info("Belum ada kunci.")
                for k in keys:
                    with st.container(border=True, key=f"card_key_{k['name']}"):
                        c1, c2 = st.columns([2.6, 1.1], vertical_alignment="center")
                        key_badge = (
                            "<span class='badge badge-valid'>Private + Public</span>"
                            if k["has_private"]
                            else "<span class='badge badge-pending'>Hanya Publik</span>"
                        )
                        c1.markdown(
                            f"**{_esc(k['name'])}** &nbsp; {key_badge}<br>"
                            f"<span style='font-size:0.78rem;color:#526277;'>Sidik jari: <code>{_esc(k['fingerprint'][:32])}…</code></span>",
                            unsafe_allow_html=True,
                        )
                        pub_path = km.key_paths(k["name"], KEYS_DIR)[1]
                        c2.download_button(
                            "⬇️ Publik .pem",
                            pub_path.read_bytes(),
                            file_name=pub_path.name,
                            key=f"dl_{k['name']}",
                            width="stretch",
                        )


# ==================================================================
# 3. STANDALONE MULTI-FORMAT SIGNER
# ==================================================================
elif active_mode == "✍️ Standalone Signer":
    st.markdown(
        """
        <div class="section-banner">
          <div>
            <div class="section-num"><b>03</b> PENANDATANGANAN MANDIRI</div>
            <div class="panel-title">Standalone Multi-Format Signer</div>
            <div class="panel-desc">Tanda tangani file eksternal (PDF, DOCX, PNG, JPEG) dengan ECDSA SECP256R1 dan sematkan QR Code 2 cm.</div>
          </div>
          <div class="panel-steps">
            <span class="step-pill"><b>PDF</b> Incremental</span>
            <span class="step-pill"><b>DOCX / IMG</b> QR + Cloud</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_sign_in, col_sign_out = st.columns([1.05, 1], gap="large")

    with col_sign_in:
        with st.container(border=True, key="card_sign_in"):
            st.markdown(
                '<div class="card-header"><h3>📤 Unggah &amp; Tanda Tangani Dokumen</h3>'
                '<span class="badge badge-info">Multi-Format</span></div>',
                unsafe_allow_html=True,
            )
            up_file = st.file_uploader("Pilih dokumen atau gambar", type=["pdf", "png", "jpg", "jpeg", "docx"], key="sign_file")
            priv_names = [k["name"] for k in keys if k["has_private"]]
            if priv_names:
                k_c1, k_c2 = st.columns(2, vertical_alignment="bottom")
                sel = k_c1.selectbox("Kunci privat tersimpan", priv_names)
                passphrase = k_c2.text_input("Passphrase kunci privat (opsional)", type="password", key="sign_pw")
            else:
                sel = None
                passphrase = st.text_input("Passphrase kunci privat (kosongkan jika tidak ada)", type="password", key="sign_pw")
            up_priv = st.file_uploader("…atau unggah kunci privat (.pem)", type=["pem"], key="sign_priv")
            signer_name = st.text_input("Nama penanda tangan", value=sel or "", max_chars=60)

            if st.button("✍️ Tanda Tangani & Sematkan QR", type="primary", width="stretch"):
                st.session_state.pop("signed", None)
                try:
                    if not up_file:
                        raise PdfError("Pilih file terlebih dahulu.")
                    if up_priv:
                        pem = up_priv.getvalue()
                    elif sel:
                        pem = km.key_paths(sel, KEYS_DIR)[0].read_bytes()
                    else:
                        raise KeyManagerError("Pilih atau unggah kunci privat.")
                    key = km.load_private_key(pem, passphrase or None)
                    with st.spinner("Menandatangani…"):
                        res = workflow.sign_any_file(up_file.getvalue(), up_file.name, key, signer_name)
                    res["filename"] = f"{Path(up_file.name).stem}_signed.{res['out_ext']}"
                    st.session_state["signed"] = res
                except (KeyManagerError, PdfError, MediaError, ValueError) as e:
                    st.error(str(e))

    with col_sign_out:
        res = st.session_state.get("signed")
        if res:
            with st.container(border=True, key="card_sign_out_res"):
                _render_banner(
                    "valid",
                    "Dokumen Berhasil Ditandatangani",
                    f"Oleh {res['signer']} pada {res['timestamp']} • ID Dokumen: {res['doc_id']}",
                )
                c1, c2 = st.columns([1.8, 1], vertical_alignment="center")
                with c1:
                    st.markdown("**SHA-256 Dokumen Asli**")
                    st.code(res["digest"], language=None)
                    st.markdown("**Tanda Tangan ECDSA (DER, Base64)**")
                    st.code(res["signature_b64"], language=None)
                with c2:
                    st.markdown("**QR Code (2 cm)**")
                    qr_b64 = base64.b64encode(res["qr_png"]).decode("ascii")
                    st.markdown(
                        f'<div class="qr-frame"><img src="data:image/png;base64,{qr_b64}" width="155" alt="QR Signature"/></div>',
                        unsafe_allow_html=True,
                    )
                    st.caption(f"Key ID: `{res['key_id']}`")
                st.download_button(
                    "⬇️ Unduh File Bertanda Tangan",
                    res["signed_bytes"],
                    file_name=res["filename"],
                    mime=res["mime_type"],
                    type="primary",
                    width="stretch",
                )
        else:
            with st.container(border=True, key="card_sign_out_info"):
                st.markdown(
                    """
                    <div class="card-header">
                      <h3>🛡️ Spesifikasi Penandatanganan</h3>
                      <span class="badge badge-muted">Siap</span>
                    </div>
                    <div class="info-feature">
                      <div class="info-feature-ico">📄</div>
                      <div>
                        <strong>PDF Incremental Append</strong>
                        <div style="font-size:0.82rem;color:#526277;">QR 2 cm ditambahkan di akhir byte file tanpa mengubah byte dokumen asli sehingga integritas hash tetap 100% terjaga.</div>
                      </div>
                    </div>
                    <div class="info-feature">
                      <div class="info-feature-ico">🖼️</div>
                      <div>
                        <strong>Gambar &amp; DOCX + Arsip Asli</strong>
                        <div style="font-size:0.82rem;color:#526277;">File PNG, JPEG, dan DOCX disematkan QR verifikasi dan dicadangkan hash aslinya untuk audit forensik.</div>
                      </div>
                    </div>
                    <div class="info-feature">
                      <div class="info-feature-ico">🔒</div>
                      <div>
                        <strong>ECDSA Kurva SECP256R1</strong>
                        <div style="font-size:0.82rem;color:#526277;">Setiap dokumen menghasilkan sidik jari SHA-256 unik dan tanda tangan DER terenkripsi.</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


# ==================================================================
# 4. VERIFIKATOR PUBLIK (TAMPER FORENSICS & PENCARIAN IDENTITAS)
# ==================================================================
else:
    st.markdown(
        """
        <div class="section-banner">
          <div>
            <div class="section-num"><b>04</b> PEMERIKSAAN KEASLIAN</div>
            <div class="panel-title">Verifikator Publik &amp; Tamper Forensics</div>
            <div class="panel-desc">Verifikasi keaslian dokumen, scan QR Code, atau cari dokumen berdasarkan identitas publik (ID Dokumen, Nomor Surat, NIM, atau Publisher).</div>
          </div>
          <div class="panel-steps">
            <span class="step-pill"><b>SHA-256</b> Integrity</span>
            <span class="step-pill"><b>ECDSA</b> Signature</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if qp_doc_id:
        with st.container(border=True, key="card_qp_doc"):
            st.info(f"🔗 Membuka verifikasi dari QR/Tautan untuk ID Dokumen: `{qp_doc_id}`")
            rec = supabase_store.get_document_record(qp_doc_id) if supabase_store.is_configured() else None
            if rec:
                _render_banner("valid", "Dokumen Ditemukan di Arsip Resmi", f"File '{rec['filename']}' terverifikasi terdaftar di arsip cloud.")
                _render_original_preview(rec)
            else:
                matches = letter_store.search_public_documents(qp_doc_id)
                if matches:
                    m = matches[0]
                    _render_banner("valid", "Dokumen Ditemukan di Arsip Resmi", f"Nomor/ID: {m.get('letter_number') or m.get('doc_id')}")
                    if m.get("signed_pdf_b64"):
                        st.download_button(
                            "⬇️ Unduh File Asli (PDF)",
                            base64.b64decode(m["signed_pdf_b64"]),
                            file_name=f"{m.get('letter_type', 'DOC')}_{m.get('student_nim', m.get('doc_id'))}.pdf",
                            mime="application/pdf",
                            type="primary",
                        )
                else:
                    _render_banner("warning", "Dokumen Tidak Ditemukan", "Dokumen dengan ID tersebut tidak ditemukan di arsip lokal/Supabase.")

    mode = st.radio(
        "Metode verifikasi",
        [
            "🔎 Cari Identitas Dokumen (NIM / Nomor Surat / ID)",
            "📄 Verifikasi Soft File (PDF / Gambar / DOCX)",
            "📷 Scan Hard File (Kamera)",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )

    if mode == "🔎 Cari Identitas Dokumen (NIM / Nomor Surat / ID)":
        with st.container(border=True, key="card_search_box"):
            search_q = st.text_input(
                "Masukkan kata kunci identitas",
                placeholder="Contoh: 21670001, 001/PRODI-TI/MAGANG/..., nama mahasiswa, atau ID dokumen",
            )
        if search_q:
            hits = letter_store.search_public_documents(search_q)
            if not hits:
                _render_banner("warning", "Tidak Ada Hasil Cocok", "Tidak ada dokumen sah yang cocok dengan kata kunci tersebut.")
            else:
                st.success(f"Ditemukan **{len(hits)}** dokumen cocok:")
                for idx, h in enumerate(hits):
                    with st.container(border=True, key=f"card_hit_{idx}_{h['doc_id']}"):
                        if h["source"] == "letter_request":
                            c_info, c_act = st.columns([2.6, 1.1], vertical_alignment="center")
                            with c_info:
                                st.markdown(
                                    f"**{_esc(h['student_name'])}** (<code>{_esc(h['student_nim'])}</code>) &nbsp; "
                                    f"<span class='badge badge-sky'>{_esc(h['letter_type'])}</span> "
                                    f"<span class='badge badge-valid'>✓ SAH</span>",
                                    unsafe_allow_html=True,
                                )
                                st.caption(f"Nomor Surat: `{h.get('letter_number')}` | ID Dokumen: `{h.get('doc_id')}`")
                            with c_act:
                                if h.get("signed_pdf_b64"):
                                    st.download_button(
                                        "⬇️ Unduh PDF Resmi",
                                        base64.b64decode(h["signed_pdf_b64"]),
                                        file_name=f"{h['letter_type']}_{h['student_nim']}_signed.pdf",
                                        mime="application/pdf",
                                        key=f"search_dl_{idx}_{h['doc_id']}",
                                        width="stretch",
                                    )
                        else:
                            st.markdown(
                                f"**{_esc(h['filename'])}** &nbsp; <span class='badge badge-valid'>✓ SAH</span>",
                                unsafe_allow_html=True,
                            )
                            st.caption(
                                f"Publisher/Signer: **{h['signer']}** | Waktu: {h['timestamp']} | "
                                f"Key ID: `{h['key_id'][:16]}…` | SHA-256: `{h['digest'][:16]}…`"
                            )
                            if supabase_store.is_configured():
                                full_rec = supabase_store.get_document_record(h["doc_id"])
                                if full_rec:
                                    _render_original_preview(full_rec)
    else:
        pub_names = [k["name"] for k in keys]
        pub = None

        if mode == "📷 Scan Hard File (Kamera)":
            col_cam_key, col_cam_in = st.columns([1, 1.35], gap="large")
            with col_cam_key:
                with st.container(border=True, key="card_cam_key"):
                    st.markdown("**🔑 Kunci Publik Penanda Tangan**")
                    v_sel = st.selectbox("Kunci publik tersimpan", pub_names) if pub_names else None
                    v_up = st.file_uploader("…atau unggah kunci publik (public_key.pem)", type=["pem"], key="ver_pub")
                    if v_up:
                        pub = km.load_public_key(v_up.getvalue())
                    elif v_sel:
                        pub = km.load_public_key(km.key_paths(v_sel, KEYS_DIR)[1].read_bytes())
                    st.caption("Pilih mode kamera: scan otomatis tanpa klik saat QR mendekat, atau ambil foto manual.")
            with col_cam_in:
                with st.container(border=True, key="card_cam_in"):
                    cam_mode = st.radio(
                        "Mode Kamera",
                        ["⚡ Scan Otomatis (Live Kamera)", "📸 Foto Manual (Ambil Gambar)"],
                        horizontal=True,
                        key="cam_scan_mode",
                        label_visibility="collapsed",
                    )
                    if cam_mode == "⚡ Scan Otomatis (Live Kamera)":
                        scan_epoch = st.session_state.get("auto_scan_epoch", 0)
                        scan_res = _QR_SCANNER_COMPONENT(
                            key=f"qr_auto_scanner_widget_{scan_epoch}",
                            on_qr_text_change=lambda: None,
                            on_frame_b64_change=lambda: None,
                            on_rescan_change=lambda: None,
                        )
                        if getattr(scan_res, "rescan", None):
                            st.session_state.pop("auto_scan_qr", None)
                        elif getattr(scan_res, "qr_text", None):
                            st.session_state["auto_scan_qr"] = scan_res.qr_text
                        elif getattr(scan_res, "frame_b64", None) and not st.session_state.get("auto_scan_qr"):
                            raw_b64 = scan_res.frame_b64.split(",", 1)[-1]
                            try:
                                decoded = _decode_qr_camera_photo(base64.b64decode(raw_b64))
                                if decoded:
                                    st.session_state["auto_scan_qr"] = decoded
                            except Exception:
                                pass
                    else:
                        cam_img = st.camera_input("Arahkan kamera ke QR Code pada dokumen cetak")

            if cam_mode == "⚡ Scan Otomatis (Live Kamera)":
                auto_qr = st.session_state.get("auto_scan_qr")
                if auto_qr:
                    c_res_info, c_res_btn = st.columns([3.5, 1], vertical_alignment="center")
                    c_res_info.caption("QR Code berhasil ditangkap otomatis oleh kamera.")
                    if c_res_btn.button("🔄 Scan QR Lain", key="clear_auto_qr", width="stretch"):
                        st.session_state.pop("auto_scan_qr", None)
                        st.session_state["auto_scan_epoch"] = st.session_state.get("auto_scan_epoch", 0) + 1
                        st.rerun()
                    with st.spinner("Memverifikasi QR & mengambil file asli dari Supabase…"):
                        _render_qr_verification_result(auto_qr, pub)
            elif cam_img is not None:
                with st.spinner("Membaca QR & mengambil file asli dari Supabase…"):
                    qr_text = _decode_qr_camera_photo(cam_img.getvalue())
                    if not qr_text:
                        _render_banner("tampered", "QR Code Tidak Terbaca", "Pastikan pencahayaan cukup dan QR fokus di kamera.")
                    else:
                        _render_qr_verification_result(qr_text, pub)
        else:
            col_vk, col_vf = st.columns([1, 1.2], gap="large")
            with col_vk:
                with st.container(border=True, key="card_ver_key"):
                    st.markdown("**🔑 1. Pilih Kunci Publik Penanda Tangan**")
                    v_sel = st.selectbox("Kunci publik tersimpan", pub_names) if pub_names else None
                    v_up = st.file_uploader("…atau unggah kunci publik penanda tangan (public_key.pem)", type=["pem"], key="ver_pub")
                    if v_up:
                        pub = km.load_public_key(v_up.getvalue())
                    elif v_sel:
                        pub = km.load_public_key(km.key_paths(v_sel, KEYS_DIR)[1].read_bytes())
            with col_vf:
                with st.container(border=True, key="card_ver_file"):
                    st.markdown("**📄 2. Unggah Dokumen untuk Audit Forensik**")
                    v_file = st.file_uploader("Unggah file bertanda tangan", type=["pdf", "png", "jpg", "jpeg", "docx"], key="ver_file")
                    run_verify = st.button("🔍 Verifikasi & Analisis Forensik", type="primary", width="stretch")

            if run_verify:
                try:
                    if not v_file:
                        raise PdfError("Pilih file bertanda tangan terlebih dahulu.")
                    ext = Path(v_file.name).suffix.lower().lstrip(".")
                    if ext == "pdf":
                        if pub is None:
                            raise KeyManagerError("Pilih atau unggah kunci publik.")
                        with st.spinner("Memverifikasi PDF…"):
                            r = workflow.verify_document(v_file.getvalue(), pub)
                        if r["status"] == "VALID":
                            _render_banner("valid", "VALID — Dokumen Asli & Utuh", r["message"])
                            tone = "is-valid"
                        elif r["status"] in ("NO_SIGNATURE", "KEY_MISMATCH"):
                            _render_banner("warning", f"PERINGATAN ({r['status']})", r["message"])
                            tone = "is-warning"
                        else:
                            _render_banner("tampered", "INVALID / TAMPERED — Manipulasi Terdeteksi", r["message"] or "File tidak dapat diproses.")
                            tone = "is-tampered"

                        # Tamper Forensics Split Panel
                        fc1, fc2 = st.columns(2, gap="medium")
                        with fc1:
                            st.markdown(
                                f"""
                                <div class="forensic-card {tone}">
                                  <div class="forensic-label">Metadata &amp; Struktur PDF</div>
                                  <div class="forensic-row"><span>Penanda tangan</span><strong>{_esc(r.get("signer") or "-")}</strong></div>
                                  <div class="forensic-row"><span>Waktu TTD</span><code>{_esc(r.get("timestamp") or "-")}</code></div>
                                  <div class="forensic-row"><span>Algoritma</span><span class="badge badge-info">{_esc(r.get("alg") or "ECDSA-P256")}</span></div>
                                  <div class="forensic-row"><span>Batas byte asli</span><code>{_esc(r.get("byte_boundary") or "-")} bytes</code></div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                        with fc2:
                            recalc = r.get("digest") or "-"
                            fp_val = (r.get("key_fingerprint") or "-")[:24]
                            st.markdown(
                                f"""
                                <div class="forensic-card {tone}">
                                  <div class="forensic-label">Recalculated SHA-256 Digest</div>
                                  <div class="forensic-hash">{_esc(recalc)}</div>
                                  <div style="margin-top:0.65rem;font-size:0.78rem;color:#526277;">
                                    Key Fingerprint: <code>{_esc(fp_val)}…</code>
                                  </div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                    else:
                        with st.spinner("Membaca QR pada file & memverifikasi…"):
                            qr_text = (
                                media_processor.decode_qr_from_docx_bytes(v_file.getvalue())
                                if ext == "docx"
                                else media_processor.decode_qr_from_image_bytes(v_file.getvalue())
                            )
                            if not qr_text:
                                _render_banner("tampered", "QR Code Tidak Ditemukan", "QR Code tidak ditemukan pada file.")
                            else:
                                _render_qr_verification_result(qr_text, pub, uploaded_bytes=v_file.getvalue())
                except (KeyManagerError, PdfError, MediaError) as e:
                    st.error(str(e))

st.markdown(
    """
    <div class="app-footer">
      <div class="footer-top">
        <div>
          <div class="footer-brand-title">InforSigned &bull; <span>UPGRIS</span></div>
          <p class="footer-text">Program Studi Informatika &mdash; Universitas PGRI Semarang</p>
        </div>
        <div class="footer-specs">
          <span class="footer-spec-chip">ECDSA SECP256R1</span>
          <span class="footer-spec-chip">SHA-256</span>
          <span class="footer-spec-chip">Incremental PDF &amp; QR 2 cm</span>
        </div>
      </div>
      <div class="footer-bottom">
        <div>&copy; 2026 InforSigned &bull; Sistem Administrasi &amp; Tanda Tangan Digital</div>
        <div>Verifikasi Kriptografi Asimetris <code>SECP256R1</code> + <code>SHA-256</code></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
