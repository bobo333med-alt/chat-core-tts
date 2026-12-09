هاهو الكود الذي استقرت اليه 


<!DOCTYPE html>
<html lang="ar" dir="rtl" id="htmlRoot">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>Chat-Core - Translator</title>
<script src="https://www.gstatic.com/firebasejs/10.8.0/firebase-app-compat.js"></script>
<script src="https://www.gstatic.com/firebasejs/10.8.0/firebase-auth-compat.js"></script>
<script src="https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore-compat.js"></script>
<style>
:root {
  --glass-bg: rgba(255, 255, 255, 0.05);
  --glass-border: rgba(255, 255, 255, 0.15);
  --glass-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
  --glass-blur: blur(12px);
  --text-main: #ffffff;
  --accent-cyan: #00f0ff;
  --accent-emerald: #10b981;
  --accent-indigo: #6366f1;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; overflow: hidden; }
body {
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  background: radial-gradient(circle at 50% 0%, #1a2a6c 0%, #0d1b3e 50%, #050a1f 100%);
  color: var(--text-main);
  display: flex; flex-direction: column; padding: 10px;
  padding-bottom: calc(10px + env(safe-area-inset-bottom));
  height: 100dvh; transition: opacity 0.3s;
}
@keyframes ringPulse { 0%, 100% { transform: scale(1); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); } 50% { transform: scale(1.06); box-shadow: 0 0 0 22px rgba(16, 185, 129, 0); } }
@keyframes slideIn { from { transform: translateY(-24px); opacity: 0; } to { transform: translateY(0); opacity: 1; } }
@keyframes pulse { 50% { transform: scale(1.1); } }

#authOverlay { position: fixed; inset: 0; background: rgba(13, 27, 62, 0.95); display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 9999999; padding: 20px; overflow-y: auto; backdrop-filter: blur(20px); }
.auth-lang-switch { position: absolute; top: 20px; right: 20px; display: flex; gap: 8px; background: rgba(255,255,255,0.1); padding: 5px; border-radius: 12px; backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.2); }
.lang-btn { background: transparent; border: none; color: rgba(255,255,255,0.6); padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: bold; transition: 0.3s; }
.lang-btn.active { background: rgba(0, 240, 255, 0.3); color: #00f0ff; box-shadow: 0 0 15px rgba(0, 240, 255, 0.5); }
.auth-box { background: rgba(26, 42, 108, 0.6); backdrop-filter: blur(20px); padding: 30px 20px; border-radius: 24px; width: 100%; max-width: 350px; box-shadow: 0 8px 32px rgba(0,0,0,0.5), inset 0 0 20px rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2); text-align: center; margin: auto; }
.auth-box h1 { color: #00f0ff; margin-bottom: 5px; font-size: 26px; text-shadow: 0 0 15px rgba(0,240,255,0.6); }
.auth-box h2 { color: #fff; margin-bottom: 20px; font-size: 18px; font-weight: normal; }
.auth-input { width: 100%; padding: 14px; margin-bottom: 15px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.2); background: rgba(0,0,0,0.4); color: #fff; outline: none; font-size: 14px; transition: 0.3s; }
.auth-input:focus { border-color: #00f0ff; box-shadow: 0 0 15px rgba(0,240,255,0.3); }
.auth-btn { width: 100%; padding: 14px; border-radius: 12px; border: none; background: linear-gradient(135deg, #00b09b, #96c93d); color: #fff; font-weight: bold; cursor: pointer; margin-bottom: 10px; transition: 0.3s; font-size: 15px; box-shadow: 0 4px 15px rgba(0,176,155,0.4); }
.auth-btn:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,176,155,0.6); }
.auth-btn.outline { background: transparent; border: 1px solid rgba(255,255,255,0.3); color: #fff; box-shadow: none; }
.auth-btn.outline:hover { background: rgba(255,255,255,0.1); transform: translateY(-2px); }
.social-btn { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; padding: 12px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.2); background: rgba(255,255,255,0.1); color: #fff; font-weight: bold; cursor: pointer; margin-bottom: 10px; transition: 0.3s; font-size: 14px; }
.social-btn:hover { background: rgba(255,255,255,0.2); transform: translateY(-2px); }
#authError { color: #ff6b6b; font-size: 13px; margin-bottom: 10px; min-height: 18px; word-wrap: break-word; }
.divider { display: flex; align-items: center; margin: 20px 0; color: rgba(255,255,255,0.5); font-size: 12px; }
.divider::before, .divider::after { content: ""; flex: 1; border-bottom: 1px solid rgba(255,255,255,0.2); margin: 0 10px; }

.overlay { position: fixed; inset: 0; background: transparent; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 15px; color: #fff; padding: 20px; z-index: 99999; overflow-y: auto; }
.overlay h1 { font-size: 32px; color: #00f0ff; margin-bottom: 5px; text-shadow: 0 0 15px rgba(0,240,255,0.4); }
.overlay h2 { font-size: 20px; color: #fff; margin-bottom: 10px; font-weight: normal; }
.mode-btn { padding: 16px 20px; font-size: 16px; border-radius: 20px; border: 1px solid rgba(255,255,255,0.2); color: #fff; cursor: pointer; width: 100%; max-width: 290px; font-weight: bold; display: flex; align-items: center; justify-content: space-between; backdrop-filter: blur(10px); transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1); box-shadow: inset 0 0 10px rgba(255,255,255,0.1), 0 4px 15px rgba(0,0,0,0.3); background: rgba(255,255,255,0.05); position: relative; }
.mode-btn:active { transform: scale(0.96); }
#btnLocal { border-color: rgba(138, 43, 226, 0.5); background: linear-gradient(90deg, rgba(138,43,226,0.2), rgba(0,0,0,0)); }
#btnRemote { border-color: rgba(16, 185, 129, 0.65); background: linear-gradient(90deg, rgba(16,185,129,0.28), rgba(0,240,255,0.08)); }
#btnLogout { border-color: rgba(255, 69, 0, 0.5); background: linear-gradient(90deg, rgba(255,69,0,0.2), rgba(0,0,0,0)); margin-top: 20px; }

/* Messenger Direct Hub */
.messenger-shell { display: flex; flex-direction: column; gap: 10px; width: 100%; max-width: 430px; height: 94dvh; background: linear-gradient(180deg, rgba(18, 32, 82, 0.88) 0%, rgba(9, 17, 46, 0.92) 100%); padding: 16px; border-radius: 26px; backdrop-filter: blur(24px); border: 1px solid rgba(255,255,255,0.18); box-shadow: 0 14px 40px rgba(0,0,0,0.65); }
.messenger-header { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 10px; border-bottom: 1px solid rgba(255,255,255,0.12); }
.messenger-header h2 { margin: 0; font-size: 19px; color: #00f0ff; display: flex; align-items: center; gap: 8px; text-shadow: 0 0 12px rgba(0,240,255,0.3); }
.messenger-card { background: rgba(0,0,0,0.28); border: 1px solid rgba(255,255,255,0.12); border-radius: 18px; padding: 11px 12px; display: flex; flex-direction: column; gap: 8px; }
.messenger-shell input[type="text"], .messenger-shell select { padding: 10px 12px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.2); background: rgba(0,0,0,0.45); color: #fff; font-size: 13px; outline: none; transition: 0.2s; }
.messenger-shell input:focus, .messenger-shell select:focus { border-color: #00f0ff; box-shadow: 0 0 10px rgba(0,240,255,0.2); }
#frMyCode { color: #00f0ff; letter-spacing: 3px; font-size: 16px; text-shadow: 0 0 10px rgba(0,240,255,0.35); }
#frCopyCode { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.2); color: #fff; padding: 5px 10px; border-radius: 9px; cursor: pointer; font-size: 13px; }
#frAddBtn { background: linear-gradient(135deg, #11998e, #38ef7d); border: none; color: #fff; padding: 0 15px; border-radius: 12px; cursor: pointer; font-size: 17px; font-weight: bold; box-shadow: 0 4px 12px rgba(16,185,129,0.35); }
#frMsg { color: #fbbf24; min-height: 16px; font-size: 12px; text-align: center; font-weight: 600; }
#frList { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; min-height: 140px; padding-left: 2px; }
.friend-item { display: flex; align-items: center; gap: 10px; background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.11); border-radius: 16px; padding: 10px 12px; transition: 0.2s; }
.friend-item:hover { background: rgba(255,255,255,0.12); border-color: rgba(0,240,255,0.28); }
.friend-avatar { position: relative; width: 42px; height: 42px; border-radius: 50%; background: linear-gradient(135deg, #6366f1, #10b981); display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 17px; color: #fff; flex-shrink: 0; box-shadow: 0 4px 12px rgba(0,0,0,0.3); }
.friend-avatar::after { content: ''; position: absolute; bottom: 1px; right: 1px; width: 10px; height: 10px; border-radius: 50%; background: #10b981; border: 2px solid #0d1b3e; }
.friend-info { flex: 1; min-width: 0; cursor: pointer; }
.friend-name { font-size: 14px; font-weight: bold; color: #fff; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.friend-sub { font-size: 11.5px; color: rgba(255,255,255,0.62); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 2px; }
.icon-pill-btn { border: none; border-radius: 11px; padding: 8px 10px; font-size: 13px; font-weight: bold; color: #fff; cursor: pointer; transition: 0.2s; display: inline-flex; align-items: center; justify-content: center; gap: 4px; box-shadow: 0 3px 10px rgba(0,0,0,0.25); }
.icon-pill-btn:active { transform: scale(0.92); }

/* Messenger 1-to-1 Chat Overlay */
#chatOverlay { background: radial-gradient(circle at 50% 0%, #1a2a6c 0%, #0d1b3e 60%, #050a1f 100%); justify-content: flex-start; gap: 8px; padding: 12px; }
.ch-topbar { width: 100%; max-width: 440px; display: flex; align-items: center; gap: 8px; background: rgba(26, 42, 108, 0.8); backdrop-filter: blur(18px); border: 1px solid rgba(255,255,255,0.2); border-radius: 18px; padding: 8px 10px; flex-shrink: 0; box-shadow: 0 6px 20px rgba(0,0,0,0.35); }
#chBack { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.2); color: #fff; border-radius: 10px; padding: 7px 11px; cursor: pointer; font-weight: bold; }
#chMsgs { flex: 1; width: 100%; max-width: 440px; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 8px; background: rgba(26, 42, 108, 0.52); backdrop-filter: blur(16px); border: 1px solid rgba(255,255,255,0.18); border-radius: 20px; }
.ch-bubble { max-width: 82%; padding: 10px 14px; border-radius: 18px; font-size: 14px; line-height: 1.5; word-wrap: break-word; border: 1px solid rgba(255,255,255,0.12); cursor: pointer; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
.ch-bubble.mine { align-self: flex-end; background: linear-gradient(135deg, rgba(99, 102, 241, 0.94), rgba(79, 70, 229, 0.94)); color: #fff; border-bottom-right-radius: 4px; }
.ch-bubble.theirs { align-self: flex-start; background: rgba(255,255,255,0.14); color: #fff; border-bottom-left-radius: 4px; }
.ch-input-row { display: flex; gap: 8px; width: 100%; max-width: 440px; flex-shrink: 0; align-items: center; padding-bottom: env(safe-area-inset-bottom); }
#chInput { flex: 1; border-radius: 22px; background: rgba(0,0,0,0.48); border: 1px solid rgba(255,255,255,0.22); color: #fff; padding: 12px 15px; font-size: 14px; outline: none; order: 0; }
#chInput:focus { border-color: #00f0ff; }
#chSend { background: linear-gradient(135deg, #4568dc, #b06ab3); border: none; color: #fff; border-radius: 50%; width: 44px; height: 44px; cursor: pointer; font-size: 16px; box-shadow: 0 4px 15px rgba(69,104,220,0.4); flex-shrink: 0; }
#chMicBtn { background: linear-gradient(135deg, #11998e, #38ef7d); border: none; color: #fff; border-radius: 50%; width: 44px; height: 44px; cursor: pointer; font-size: 17px; flex-shrink: 0; box-shadow: 0 4px 12px rgba(16,185,129,0.35); }
#chMicBtn.recording { background: #ef4444; animation: pulse 0.8s infinite; }

/* Face-to-Face & Call Room UI */
.top-header { display: flex; justify-content: center; align-items: center; width: 100%; margin-bottom: 10px; flex-shrink: 0; position: relative; z-index: 10001; }
.top-bar { display: flex; justify-content: space-between; align-items: center; background: rgba(26, 42, 108, 0.6); padding: 8px 15px; border-radius: 16px; width: 95%; max-width: 400px; backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,0.2); box-shadow: 0 8px 32px rgba(0,0,0,0.3); }
.user-section { display: flex; align-items: center; gap: 6px; }
.lang-select { padding: 0 5px; border-radius: 8px; background: rgba(0,0,0,0.4); color: #fff; border: 1px solid rgba(255,255,255,0.2); font-size: 10px; outline: none; width: 85px !important; height: 28px; text-align: center; }
.mic-btn { width: 44px; height: 44px; border-radius: 50%; border: none; color: #fff; font-size: 18px; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.3s; box-shadow: 0 4px 10px rgba(0,0,0,0.3); }
.mic-btn.blue { background: #6366f1; } .mic-btn.green { background: #10b981; }
.mic-btn.recording { background: #ef4444 !important; animation: pulse 0.8s infinite; box-shadow: 0 0 15px rgba(239,68,68,0.6); }
.mic-btn:disabled { background: #475569 !important; opacity: 0.5; }

#avatar-wrap { width: 100px; height: 100px; margin: 0 auto 10px; position: relative; display: flex; align-items: center; justify-content: center; flex-shrink: 0; cursor: pointer; transition: all 0.3s; }
#avatar-container { width: 90px; height: 90px; border-radius: 50%; overflow: hidden; background: #1e293b; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 20px rgba(0,240,255,0.2); z-index: 1; transition: all 0.3s; border: 2px solid rgba(255,255,255,0.2); }
#avatar-logo, #avatar-video { width: 100%; height: 100%; object-fit: cover; display: block; }
#avatar-video { display: none; }
#avatar-wrap.fullscreen { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; z-index: 9999; background: #000; }
#avatar-wrap.fullscreen #avatar-container { width: 100vw; height: 100vh; border-radius: 0 !important; background: transparent; box-shadow: none; border: none; }
#avatar-wrap.fullscreen #avatar-logo, #avatar-wrap.fullscreen #avatar-video { object-fit: contain; width: 100vw; height: 100vh; }
#avatar-wrap.fullscreen #closeFullscreen { display: flex; }
#removeAvatarBtn { display: none; position: absolute; top: 50%; right: -15px; transform: translateY(-50%); width: 24px; height: 24px; border-radius: 50%; background: #000; border: 2px solid #fff; cursor: pointer; z-index: 999; color: white; font-weight: bold; font-size: 14px; align-items: center; justify-content: center; }
body.remote-mode #avatar-wrap { display: none !important; }

#closeFullscreen, #closeVideoFullscreen { display: none; position: fixed; background: #e57373; border: none; width: 50px; height: 50px; border-radius: 50%; cursor: pointer; z-index: 10000; align-items: center; justify-content: center; box-shadow: 0 4px 10px rgba(0,0,0,0.3); }
.inner-white-dot { width: 14px; height: 14px; background: #fff; border-radius: 50%; }
#closeFullscreen { top: 80px; right: 20px; } #closeVideoFullscreen { top: 20px; right: 20px; }

#videoContainer { display: none; position: relative; width: 100%; max-width: 400px; height: 200px; margin: 0 auto 10px; background: #000; border-radius: 16px; overflow: hidden; box-shadow: 0 8px 25px rgba(0,0,0,0.5); cursor: pointer; transition: all 0.3s; z-index: 500; border: 1px solid rgba(255,255,255,0.1); }
#remoteVideo { width: 100%; height: 100%; object-fit: cover; pointer-events: none; }
#localVideo { position: absolute; bottom: 10px; right: 10px; width: 80px; height: 100px; object-fit: cover; border-radius: 12px; border: 2px solid rgba(255,255,255,0.5); background: #1e293b; z-index: 2; pointer-events: auto; }
#videoStatus { position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.6); padding: 4px 8px; border-radius: 6px; font-size: 10px; color: #10b981; z-index: 2; pointer-events: none; }
#tapToPlayOverlay { display: none; position: absolute; inset: 0; background: rgba(0,0,0,0.7); color: #fff; z-index: 10; align-items: center; justify-content: center; flex-direction: column; font-weight: bold; font-size: 16px; cursor: pointer; }
body.video-maximized #videoContainer { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; max-width: 100vw; z-index: 99999; margin: 0; border-radius: 0; }
body.video-maximized #localVideo { width: 90px; height: 130px; bottom: 20px; right: 20px; border-radius: 12px; }
body.video-maximized #closeVideoFullscreen { display: flex; }
body.video-maximized #topHeader, body.video-maximized #extraControls, body.video-maximized #chatContainer, body.video-maximized #inputRow, body.video-maximized #status, body.video-maximized #remoteBar { display: none !important; }

#floatingMicBtn { position: fixed; bottom: 30px; left: 50%; transform: translateX(-50%); width: 60px; height: 60px; border-radius: 50%; background: linear-gradient(135deg, #11998e, #38ef7d); color: white; display: none; align-items: center; justify-content: center; box-shadow: 0 8px 25px rgba(56,239,125,0.4); z-index: 100000; border: 1px solid rgba(255,255,255,0.2); cursor: pointer; transition: all 0.3s; }
#floatingMicBtn.recording { background: #ef4444 !important; animation: pulse 0.8s infinite; box-shadow: 0 0 20px rgba(239,68,68,0.8); }
body.video-maximized #floatingMicBtn { display: flex; }

.chat-container { position: relative; flex: 1; display: flex; flex-direction: column; margin-bottom: 10px; min-height: 100px; }
#chat { flex: 1; background: rgba(26, 42, 108, 0.6); backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,0.2); box-shadow: 0 8px 32px rgba(0,0,0,0.3); border-radius: 20px; padding: 15px; overflow-y: auto; }
.msg { padding: 12px 16px; border-radius: 16px; margin-bottom: 8px; max-width: 85%; line-height: 1.6; word-wrap: break-word; font-size: 15px; transition: opacity 0.2s; cursor: pointer; box-shadow: 0 4px 15px rgba(0,0,0,0.1); user-select: none; }
.msg:active { opacity: 0.7; }
.msg.playing { box-shadow: 0 0 20px rgba(0, 240, 255, 0.6); border: 1px solid #00f0ff; }
.user-a { background: linear-gradient(135deg, rgba(99, 102, 241, 0.9), rgba(79, 70, 229, 0.9)); margin-right: auto; border-bottom-right-radius: 4px; color: #fff; border: 1px solid rgba(255,255,255,0.1); }
.user-b { background: linear-gradient(135deg, rgba(16, 185, 129, 0.9), rgba(5, 150, 105, 0.9)); margin-left: auto; border-bottom-left-radius: 4px; color: #fff; border: 1px solid rgba(255,255,255,0.1); }
.bot { background: rgba(0,0,0,0.4); border: 1px solid rgba(255,255,255,0.05); margin: 0 auto 8px auto; text-align: center; font-style: italic; font-size: 13px; cursor: default; backdrop-filter: blur(5px); }
.lang-tag { display: inline-block; font-size: 10px; padding: 2px 6px; background: rgba(255,255,255,0.15); border-radius: 6px; margin-right: 6px; opacity: 0.8; font-weight: bold; }
#clearBtn { position: absolute; bottom: 2px; left: 10px; width: 32px; height: 32px; border-radius: 50%; background: #f6ad55; border: 2px solid #dd6b20; cursor: pointer; display: flex; align-items: center; justify-content: center; z-index: 10; box-shadow: 0 4px 10px rgba(0,0,0,0.3); }
#clearBtn svg { fill: #2d3748; width: 16px; height: 16px; }
#imagePreviewContainer { display: none; position: absolute; bottom: 60px; right: 10px; background: rgba(26, 42, 108, 0.6); backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,0.2); border-radius: 12px; padding: 5px; align-items: center; gap: 8px; z-index: 1000; box-shadow: 0 8px 32px rgba(0,0,0,0.3); }
#imagePreview { width: 45px; height: 45px; border-radius: 8px; object-fit: cover; }
#cancelImageBtn { background: #dc2626; color: #fff; border: none; border-radius: 50%; width: 22px; height: 22px; cursor: pointer; display: flex; align-items: center; justify-content: center; font-size: 12px; box-shadow: 0 2px 5px rgba(0,0,0,0.3); }

.row { display: flex; gap: 8px; align-items: center; flex-shrink: 0; position: relative; }
input[type=text] { flex: 1; padding: 12px 15px; border-radius: 20px; border: 1px solid rgba(255,255,255,0.2); background: rgba(0,0,0,0.4); color: #fff; font-size: 14px; order: 3; outline: none; backdrop-filter: blur(5px); }
input[type=text]:focus { border-color: #00f0ff; box-shadow: 0 0 10px rgba(0,240,255,0.1); }
button.btn { padding: 0; border: none; border-radius: 50%; font-weight: bold; width: 42px; height: 42px; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.3s; box-shadow: 0 4px 10px rgba(0,0,0,0.2); }
#musicBtn { background: rgba(255,255,255,0.1); color: #fff; order: 1; font-size: 18px; border: 1px solid rgba(255,255,255,0.2); }
#mediaBtn { background: linear-gradient(135deg, #4568dc, #b06ab3); color: #ffffff; order: 2; font-size: 24px; width: 38px; height: 38px; padding-bottom: 2px; font-weight: normal; }
#remoteMicBtn { background: linear-gradient(135deg, #11998e, #38ef7d); color: #fff; order: 2; width: 46px; height: 46px; border-radius: 50%; box-shadow: 0 4px 15px rgba(56,239,125,0.4); display: none; transition: all 0.3s ease; border: 1px solid rgba(255,255,255,0.2); }
#remoteMicBtn.recording { background: #ef4444 !important; box-shadow: 0 0 20px rgba(239,68,68,0.8); animation: pulse 1s infinite; }
#toggleCamBtn { background: rgba(255,255,255,0.1); color: #fff; order: 2; width: 46px; height: 46px; border-radius: 50%; display: none; border: 1px solid rgba(255,255,255,0.2); cursor: pointer; transition: all 0.3s ease; }
#toggleCamBtn.off { background: #ef4444; }
#sendBtn { background: linear-gradient(135deg, #4568dc, #b06ab3); order: 4; color: #fff; }
#sendBtn svg { width: 20px; height: 20px; fill: white; transform: translateX(-2px) translateY(2px); }
#stopAudioBtn { position: absolute; left: 10px; top: 50%; transform: translateY(-50%); width: 32px; height: 32px; border-radius: 50%; background: #f6ad55; border: 2px solid #dd6b20; cursor: pointer; display: flex; align-items: center; justify-content: center; z-index: 10; outline: none; }
#stopAudioBtn svg { fill: #2d3748; width: 14px; height: 14px; }
#status { text-align: center; font-size: 13px; color: #00f0ff; margin-top: 6px; min-height: 18px; font-weight: bold; text-shadow: 0 0 5px rgba(0,240,255,0.3); }

.extra-controls { display: flex; gap: 8px; margin-bottom: 10px; justify-content: center; flex-wrap: wrap; width: 100%; padding: 0 5px; align-items: center; }
.extra-controls button, .extra-controls select { padding: 8px 15px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.2); background: rgba(255,255,255,0.1); color: #fff; font-size: 11px; cursor: pointer; outline: none; white-space: nowrap; font-weight: bold; display: inline-flex; align-items: center; justify-content: center; backdrop-filter: blur(5px); transition: 0.3s; }
.extra-controls button:active { transform: scale(0.95); }
.toggle-btn { background: rgba(255,255,255,0.1) !important; color: white !important; transition: 0.3s; border: 1px solid rgba(255,255,255,0.2) !important; }
.toggle-btn.active { background: rgba(16, 185, 129, 0.3) !important; border-color: #10b981 !important; color: #10b981 !important; box-shadow: 0 0 10px rgba(16,185,129,0.2); }
.btn-back { background: rgba(239, 68, 68, 0.3) !important; border-color: #ef4444 !important; color: #fff !important; }
body.remote-mode #extraControls { justify-content: space-between; padding: 0 10px; }
body.remote-mode #extraControls > * { flex: 1 1 30%; }

#actionMenu { display: none; position: fixed; background: rgba(30, 41, 59, 0.8); backdrop-filter: blur(15px); border: 1px solid rgba(255,255,255,0.15); border-radius: 16px; padding: 12px; z-index: 2000; flex-direction: column; gap: 8px; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }
.action-btn { padding: 10px 15px; border-radius: 10px; border: none; background: rgba(255,255,255,0.05); color: #fff; font-size: 14px; cursor: pointer; display: flex; align-items: center; gap: 10px; transition: 0.2s; }
.action-btn:hover { background: rgba(255,255,255,0.15); }
#musicMenu { display: none; position: fixed; background: rgba(30, 41, 59, 0.8); backdrop-filter: blur(15px); border: 1px solid rgba(255,255,255,0.15); border-radius: 16px; padding: 12px; z-index: 2000; width: 220px; max-height: 300px; overflow-y: auto; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }
#musicMenu h4 { font-size: 13px; margin-bottom: 10px; text-align: center; color: #00f0ff; }
.music-item { padding: 8px; border-radius: 8px; cursor: pointer; font-size: 13px; margin-bottom: 5px; background: rgba(255,255,255,0.05); display: flex; justify-content: space-between; align-items: center; transition: 0.2s; }
.music-item:hover { background: rgba(255,255,255,0.15); } .music-item.active { background: rgba(0, 240, 255, 0.2); color: #00f0ff; font-weight: bold; border: 1px solid rgba(0,240,255,0.3); }
.music-item.add-more, .music-item.stop-btn, .music-item.pause-btn { text-align: center; font-weight: bold; justify-content: center; }
.music-item.add-more { background: rgba(34, 197, 94, 0.2); color: #22c55e; border: 1px solid rgba(34,197,94,0.3); }
.music-item.stop-btn { background: rgba(153, 27, 27, 0.3); color: #ef4444; border: 1px solid rgba(239,68,68,0.3); margin-bottom: 8px; }
.music-item.pause-btn { background: rgba(71, 85, 105, 0.5); margin-bottom: 8px; }
.song-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; text-align: left; direction: ltr; }
.delete-song { color: #ef4444; font-weight: bold; padding: 0 6px; font-size: 15px; }

#remoteBar { display: none; background: rgba(26, 42, 108, 0.72); backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,0.2); padding: 10px 15px; border-radius: 16px; margin-bottom: 10px; justify-content: space-between; align-items: center; color: #fff; font-size: 13px; box-shadow: 0 8px 32px rgba(0,0,0,0.3); }
#remoteBar .room-info { display: flex; align-items: center; gap: 8px; justify-content: center; flex: 1; }
#remoteBar strong { color: #00f0ff; letter-spacing: 1px; font-size: 14px; }

#callOverlay { display: none; position: fixed; inset: 0; background: rgba(5, 10, 31, 0.96); backdrop-filter: blur(20px); z-index: 9999998; flex-direction: column; align-items: center; justify-content: center; gap: 25px; }
#callOverlay.active { display: flex; animation: slideIn 0.3s ease; }
.call-avatar { width: 130px; height: 130px; border-radius: 50%; background: linear-gradient(135deg, #10b981, #3b82f6); display: flex; align-items: center; justify-content: center; font-size: 54px; animation: ringPulse 1.5s infinite; box-shadow: 0 0 40px rgba(16, 185, 129, 0.5); }
.call-name { font-size: 26px; font-weight: bold; color: #fff; }
.call-status { font-size: 15px; color: rgba(255,255,255,0.75); }
.call-actions { display: flex; gap: 40px; }
.call-btn { width: 68px; height: 68px; border-radius: 50%; border: none; display: flex; align-items: center; justify-content: center; font-size: 26px; cursor: pointer; transition: 0.3s; box-shadow: 0 8px 25px rgba(0,0,0,0.3); }
.call-btn.accept { background: #10b981; color: #fff; }
.call-btn.decline { background: #ef4444; color: #fff; }
.call-btn:active { transform: scale(0.9); }
</style>
</head>
<body>

<div id="authOverlay">
  <div class="auth-lang-switch">
    <button class="lang-btn active" onclick="changeAuthLang('ar')">AR</button>
    <button class="lang-btn" onclick="changeAuthLang('fr')">FR</button>
    <button class="lang-btn" onclick="changeAuthLang('en')">EN</button>
  </div>
  <div class="auth-box">
    <h1>🌐 Chat-Core</h1>
    <h2 id="authTitle">تسجيل الدخول</h2>
    <div id="authError"></div>
    <input type="email" id="authEmail" class="auth-input" placeholder="البريد الإلكتروني">
    <input type="password" id="authPassword" class="auth-input" placeholder="كلمة المرور">
    <button id="authSubmitBtn" class="auth-btn" onclick="handleEmailAuth()">دخول</button>
    <button id="authToggleBtn" class="auth-btn outline" onclick="toggleAuthMode()">إنشاء حساب جديد</button>
    <div class="divider" id="authDivider">أو</div>
    <button class="social-btn" onclick="loginWithGoogle()" id="btnAuthGoogle">🌐 Google</button>
    <button class="social-btn" onclick="loginWithGithub()" id="btnAuthGithub">🐙 GitHub</button>
    <button class="social-btn" onclick="loginWithTwitter()" id="btnAuthTwitter">🐦 X</button>
  </div>
</div>

<button id="floatingMicBtn" title="Talk"><svg viewBox="0 0 24 24" width="30" height="30" fill="white"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/><path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/></svg></button>

<div class="overlay" id="landingOverlay" style="display:none;">
  <h1>🌐 Chat-Core</h1>
  <p id="landingSubtitle" style="color:rgba(255,255,255,0.65); font-size:14px; margin-bottom:15px;">اختر وضع التشغيل</p>
  <button class="mode-btn" id="btnLocal"><span id="btnLocalLabel">🌐 Face-to-Face</span></button>
  <button class="mode-btn" id="btnRemote">
    <span id="btnRemoteLabel">💬 Remote Mode</span>
    <span id="friendsBadge" style="display:none; min-width:24px; height:24px; border-radius:12px; background:#ef4444; font-size:12px; line-height:24px; text-align:center; padding:0 6px; box-shadow:0 0 10px rgba(239,68,68,0.5);">0</span>
  </button>
  <button class="mode-btn" id="btnLogout"><span id="btnLogoutLabel">🚪 تسجيل الخروج</span></button>
</div>

<!-- Messenger Direct Hub -->
<div class="overlay" id="remoteJoinOverlay" style="display:none; padding:12px;">
  <div class="messenger-shell">
    <div class="messenger-header">
      <h2>💬 <span id="frTitle">Messenger</span></h2>
      <div style="display:flex; align-items:center; gap:6px;">
        <select id="playerLang" title="Language">
          <option value="ar">🇹🇳 العربية</option><option value="fr">🇫🇷 Français</option><option value="en">🇬🇧 English</option>
          <option value="de">🇩🇪 Deutsch</option><option value="tr">🇹🇷 Türkçe</option><option value="it">🇮🇹 Italiano</option>
          <option value="zh">🇨🇳 中文</option><option value="ru">🇷🇺 Русский</option><option value="es">🇪🇸 Español</option>
          <option value="pt">🇵🇹 Português</option><option value="nl">🇳🇱 Nederlands</option><option value="no">🇳🇴 Norsk</option>
        </select>
        <button id="backToLandingBtn" style="background:rgba(239,68,68,0.25); border:1px solid #ef4444; color:#fff; padding:8px 12px; border-radius:10px; cursor:pointer; font-weight:bold;">←</button>
      </div>
    </div>

    <div style="font-size:13px; color:#00f0ff; font-weight:bold; display:flex; align-items:center; justify-content:space-between;" id="frListTitleRow">
      <span id="frListTitle">المحادثات والأصدقاء</span>
      <span id="frOnlinePill" style="font-size:11px; color:#10b981; background:rgba(16,185,129,0.14); border:1px solid rgba(16,185,129,0.3); padding:3px 9px; border-radius:999px;">مباشر</span>
    </div>
    <div id="frList"></div>

    <div id="frRequestsBox" class="messenger-card" style="display:none;">
      <div style="font-size:12px; color:#00f0ff; font-weight:bold;" id="frReqTitle">طلبات الصداقة</div>
      <div id="frRequests" style="display:flex; flex-direction:column; gap:6px;"></div>
    </div>

    <div class="messenger-card">
      <div style="display:flex; align-items:center; justify-content:space-between; gap:8px;">
        <span style="font-size:12px; color:rgba(255,255,255,0.72);" id="frMyCodeLabel">كود الصداقة الخاص بك:</span>
        <div style="display:flex; align-items:center; gap:6px;">
          <strong id="frMyCode">--------</strong>
          <button id="frCopyCode" title="Copy">📋</button>
        </div>
      </div>
      <div style="display:flex; gap:8px;">
        <input type="text" id="frAddInput" placeholder="أدخل كود الصديق لإضافته" maxlength="8" style="flex:1; text-transform:uppercase; text-align:center; letter-spacing:2px; order:0;">
        <button id="frAddBtn" title="Add">➕</button>
      </div>
      <div id="frMsg"></div>
    </div>
  </div>
</div>

<!-- 1-to-1 Messenger Chat Overlay -->
<div class="overlay" id="chatOverlay" style="display:none;">
  <div class="ch-topbar">
    <button id="chBack">←</button>
    <div style="flex:1; min-width:0;">
      <strong id="chName" style="display:block; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:15px; color:#fff;"></strong>
      <span id="chSubStatus" style="font-size:11px; color:#10b981;">متصل</span>
    </div>
    <button id="chTransToggle" class="toggle-btn active" style="padding:6px 9px; border-radius:10px; font-size:11px; cursor:pointer;">🌐 ON</button>
    <select id="chLang" class="lang-select" style="width:82px; height:32px; font-size:11px; border-radius:10px;"></select>
    <button id="chVoiceCallBtn" class="icon-pill-btn" style="background:#10b981;">📞</button>
    <button id="chVideoCallBtn" class="icon-pill-btn" style="background:#3b82f6;">📹</button>
  </div>
  <div id="chMsgs"></div>
  <div id="chStatus" style="min-height:16px; font-size:12px; color:#fbbf24; width:100%; max-width:440px; text-align:center; font-weight:bold;"></div>
  <div class="ch-input-row">
    <button id="chMicBtn">🎤</button>
    <input type="text" id="chInput" maxlength="2000" placeholder="اكتب رسالة...">
    <button id="chSend">➤</button>
  </div>
</div>

<!-- Call / Remote Live Room Bar -->
<div id="remoteBar">
  <button id="transToggleBtnRoom" class="toggle-btn active" style="font-size: 11px; padding: 6px 12px; border-radius:8px;">🌐 ON</button>
  <div class="room-info">
    <span>📞 <strong id="roomCodeLabel">Call</strong></span>
  </div>
  <span id="onlineCount">1/2</span>
</div>

<div class="top-header" id="topHeader" style="display:none;">
  <div class="top-bar" id="topBar">
    <div class="user-section" id="friendSection">
      <span id="friendLabel" style="font-size:9px; color:rgba(255,255,255,0.6);">Friend</span>
      <select id="langB" class="lang-select"></select>
      <button id="micB" class="mic-btn green">🎤</button>
    </div>
    <div class="user-section" id="youSection">
      <span id="youLabel" style="font-size:9px; color:rgba(255,255,255,0.6);">You</span>
      <select id="langA" class="lang-select"></select>
      <button id="micA" class="mic-btn blue">🎤</button>
    </div>
  </div>
</div>

<div class="extra-controls" id="extraControls" style="display:none;">
  <button id="transToggleBtnLocal" class="toggle-btn active">🌐 Translator ON</button>
  <select id="voiceSelect"></select>
  <button id="uploadBtn">📁 Avatar</button>
  <button id="backBtn" class="btn-back">إنهاء / رجوع</button>
</div>

<div id="videoContainer">
  <video id="remoteVideo" autoplay playsinline></video>
  <video id="localVideo" autoplay playsinline muted></video>
  <div id="videoStatus">📡 متصل بالمكالمة</div>
  <div id="tapToPlayOverlay">▶️ اضغط لتشغيل الفيديو</div>
  <button id="closeVideoFullscreen"><div class="inner-white-dot"></div></button>
</div>

<div id="avatar-wrap" style="display:none;">
  <div id="avatar-container">
    <img id="avatar-logo" src="https://cdn.jsdelivr.net/gh/bobo333med-alt/vibe-core@main/image_718b1365.jpg" alt="Logo" onerror="this.src='https://cdn.jsdelivr.net/gh/bobo333med-alt/vibe-core@main/image_bb189f9b%20%281%29.jpg'">
    <video id="avatar-video" autoplay loop muted playsinline></video>
  </div>
  <button id="removeAvatarBtn">✕</button>
  <button id="closeFullscreen"><div class="inner-white-dot"></div></button>
</div>

<div class="chat-container" id="chatContainer" style="display:none;">
  <div id="chat"></div>
  <button id="clearBtn"><svg viewBox="0 0 24 24"><path d="M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z"/></svg></button>
</div>

<div id="imagePreviewContainer">
  <img id="imagePreview" src="" alt="Preview">
  <button id="cancelImageBtn">✕</button>
</div>

<div class="row" id="inputRow" style="display:none;">
  <button class="btn" id="musicBtn">🎵</button>
  <button class="btn" id="mediaBtn">+</button>
  <button class="btn" id="toggleCamBtn"><svg viewBox="0 0 24 24" width="20" height="20" fill="white"><path d="M17 10.5V7c0-.55-.45-1-1-1H4c-.55 0-1 .45-1 1v10c0 .55.45 1 1 1h12c.55 0 1-.45 1-1v-3.5l4 4v-11l-4 4zM14 13H6v-2h8v2z"/></svg></button>
  <button class="btn" id="remoteMicBtn"><svg viewBox="0 0 24 24" width="20" height="20" fill="white"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/><path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/></svg></button>
  <div style="flex: 1; position: relative; display: flex; align-items: center; order: 3;">
    <input type="text" id="textInput" placeholder="Type..." style="width: 100%; order: 0;" />
    <button id="stopAudioBtn"><svg viewBox="0 0 24 24"><path d="M6 6h12v12H6z"/></svg></button>
  </div>
  <button class="btn" id="sendBtn"><svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg></button>
</div>
<div id="status" class="status-text" style="display:none;">Ready</div>

<div id="actionMenu">
  <button class="action-btn" id="menuCamera">📸 Camera</button>
  <button class="action-btn" id="menuGallery">🖼️ Gallery</button>
  <button class="action-btn" id="menuVideo">🎬 Video</button>
</div>
<input type="file" id="cameraUpload" accept="image/*" capture="environment" style="display: none;">
<input type="file" id="galleryUpload" accept="image/*" style="display: none;">
<input type="file" id="videoUpload" accept="video/*,audio/*" style="display: none;">
<input type="file" id="audioUpload" accept="audio/*" multiple style="display: none;">
<input type="file" id="videoAvatarUpload" accept="video/*" style="display: none;">
<audio id="bgAudio"></audio>
<div id="musicMenu"><h4 id="playlistTitle">🎵 Playlist</h4><div id="musicList"></div></div>

<div id="callOverlay">
  <div class="call-avatar" id="callIcon">📞</div>
  <div class="call-name" id="callName">Unknown</div>
  <div class="call-status" id="callStatus">Incoming call...</div>
  <div class="call-actions">
    <button class="call-btn decline" id="callDecline">✕</button>
    <button class="call-btn accept" id="callAccept">📞</button>
  </div>
</div>

<script>
'use strict';

const firebaseConfig = {
  apiKey: "AIzaSyCCp08HOuP4vpXlvBkzjOgGAwQoeTsOKJ8",
  authDomain: "chat-core-app.firebaseapp.com",
  projectId: "chat-core-app",
  storageBucket: "chat-core-app.firebasestorage.app",
  messagingSenderId: "216958872856",
  appId: "1:216958872856:web:f03d559611b327c91b426d",
  measurementId: "G-DHB0S6TW96"
};
firebase.initializeApp(firebaseConfig);
const auth = firebase.auth();
const db = firebase.firestore();

let isLoginMode = true, currentUser = null, currentAuthLang = 'ar';

const AUTH_TRANS = {
  'ar': { loginTitle: 'تسجيل الدخول', registerTitle: 'إنشاء حساب جديد', email: 'البريد الإلكتروني', pass: 'كلمة المرور', btnLogin: 'دخول', btnRegister: 'تسجيل', toggleToReg: 'إنشاء حساب جديد', toggleToLogin: 'لديك حساب بالفعل؟ سجل دخولك', or: 'أو', google: 'تسجيل الدخول بواسطة Google', github: 'تسجيل الدخول بواسطة GitHub', twitter: 'تسجيل الدخول بواسطة X' },
  'fr': { loginTitle: 'Connexion', registerTitle: 'Créer un compte', email: 'Adresse e-mail', pass: 'Mot de passe', btnLogin: 'Se connecter', btnRegister: "S'inscrire", toggleToReg: 'Créer un compte', toggleToLogin: 'Déjà un compte ? Connectez-vous', or: 'Ou', google: 'Continuer avec Google', github: 'Continuer avec GitHub', twitter: 'Continuer avec X' },
  'en': { loginTitle: 'Login', registerTitle: 'Create Account', email: 'Email Address', pass: 'Password', btnLogin: 'Login', btnRegister: 'Register', toggleToReg: 'Create Account', toggleToLogin: 'Already have an account? Login', or: 'Or', google: 'Continue with Google', github: 'Continue with GitHub', twitter: 'Continue with X' }
};

const UI_LOCALE = {
  ar: {
    chooseMode: 'اختر وضع التشغيل',
    localMode: '🌐 محادثة مباشرة (Face-to-Face)',
    remoteMode: '💬 مسنجر (Remote Mode)',
    logout: '🚪 تسجيل الخروج',
    friend: 'الصديق',
    you: 'أنت',
    transOn: '🌐 الترجمة مفعلة',
    transOff: '🌐 الترجمة متوقفة',
    avatarBtn: '📁 صورة رمزية',
    backBtn: 'إنهاء / رجوع',
    typePh: 'اكتب رسالة...',
    ready: 'جاهز',
    onlineBadge: 'مباشر',
    chatOnline: 'متصل',
    chatTransActive: 'الترجمة الفورية مفعلة 🌐',
    chatSameLang: 'دردشة مباشرة بنفس اللغة 💬',
    chatPh: 'اكتب رسالة...',
    videoConnected: '📡 متصل بالمكالمة',
    tapToPlay: '▶️ اضغط لتشغيل الفيديو',
    menuCamera: '📸 الكاميرا',
    menuGallery: '🖼️ المعرض',
    menuVideo: '🎬 فيديو',
    playlistTitle: '🎵 قائمة التشغيل',
    stopMusic: '🛑 إيقاف',
    playMusic: '▶️ تشغيل',
    pauseMusic: '⏸️ إيقاف مؤقت',
    addMusic: '➕ إضافة',
    voices: [['man','👨 رجل'],['woman','👩 امرأة'],['girl','👧 فتاة'],['child','🧒 طفل']],
    langs: [['ar','العربية'],['fr','الفرنسية'],['en','الإنجليزية'],['de','الألمانية'],['tr','التركية'],['it','الإيطالية'],['zh','الصينية'],['ru','الروسية'],['es','الإسبانية'],['pt','البرتغالية'],['nl','الهولندية'],['no','النرويجية']]
  },
  fr: {
    chooseMode: 'Choisissez un mode',
    localMode: '🌐 Face-à-Face',
    remoteMode: '💬 Messenger (Remote)',
    logout: '🚪 Déconnexion',
    friend: 'Ami',
    you: 'Vous',
    transOn: '🌐 Traduction ON',
    transOff: '🌐 Traduction OFF',
    avatarBtn: '📁 Avatar',
    backBtn: 'Quitter / Retour',
    typePh: 'Écrire un message...',
    ready: 'Prêt',
    onlineBadge: 'En ligne',
    chatOnline: 'Connecté',
    chatTransActive: 'Traduction instantanée active 🌐',
    chatSameLang: 'Discussion directe même langue 💬',
    chatPh: 'Écrire un message...',
    videoConnected: '📡 Appel connecté',
    tapToPlay: '▶️ Appuyer pour lire la vidéo',
    menuCamera: '📸 Caméra',
    menuGallery: '🖼️ Galerie',
    menuVideo: '🎬 Vidéo',
    playlistTitle: '🎵 Liste de lecture',
    stopMusic: '🛑 Arrêter',
    playMusic: '▶️ Lecture',
    pauseMusic: '⏸️ Pause',
    addMusic: '➕ Ajouter',
    voices: [['man','👨 Homme'],['woman','👩 Femme'],['girl','👧 Fille'],['child','🧒 Enfant']],
    langs: [['ar','Arabe'],['fr','Français'],['en','Anglais'],['de','Allemand'],['tr','Turc'],['it','Italien'],['zh','Chinois'],['ru','Russe'],['es','Espagnol'],['pt','Portugais'],['nl','Néerlandais'],['no','Norvégien']]
  },
  en: {
    chooseMode: 'Choose operating mode',
    localMode: '🌐 Face-to-Face',
    remoteMode: '💬 Messenger (Remote)',
    logout: '🚪 Logout',
    friend: 'Friend',
    you: 'You',
    transOn: '🌐 Translator ON',
    transOff: '🌐 Translator OFF',
    avatarBtn: '📁 Avatar',
    backBtn: 'End / Back',
    typePh: 'Type...',
    ready: 'Ready',
    onlineBadge: 'Live',
    chatOnline: 'Online',
    chatTransActive: 'Instant translation ON 🌐',
    chatSameLang: 'Direct same-language chat 💬',
    chatPh: 'Type a message...',
    videoConnected: '📡 Call connected',
    tapToPlay: '▶️ Tap to play video',
    menuCamera: '📸 Camera',
    menuGallery: '🖼️ Gallery',
    menuVideo: '🎬 Video',
    playlistTitle: '🎵 Playlist',
    stopMusic: '🛑 Stop',
    playMusic: '▶️ Play',
    pauseMusic: '⏸️ Pause',
    addMusic: '➕ Add',
    voices: [['man','👨 Men'],['woman','👩 Woman'],['girl','👧 Girl'],['child','🧒 Child']],
    langs: [['ar','Arabic'],['fr','French'],['en','English'],['de','German'],['tr','Turkish'],['it','Italian'],['zh','Chinese'],['ru','Russian'],['es','Spanish'],['pt','Portuguese'],['nl','Dutch'],['no','Norwegian']]
  }
};
const uiT = k => (UI_LOCALE[currentAuthLang] || UI_LOCALE.ar)[k];

function populateLangSelect(selectEl, list, defaultVal) {
  if (!selectEl) return;
  const prev = selectEl.value || defaultVal;
  selectEl.innerHTML = '';
  list.forEach(([v, label]) => {
    const o = document.createElement('option');
    o.value = v; o.textContent = label;
    selectEl.appendChild(o);
  });
  if (prev) selectEl.value = prev;
}

function applyFullAppLanguage(lang) {
  const L = UI_LOCALE[lang] || UI_LOCALE.ar;
  $('landingSubtitle').textContent = L.chooseMode;
  $('btnLocalLabel').textContent = L.localMode;
  $('btnRemoteLabel').textContent = L.remoteMode;
  $('btnLogoutLabel').textContent = L.logout;
  $('frOnlinePill').textContent = L.onlineBadge;
  $('friendLabel').textContent = L.friend;
  $('youLabel').textContent = L.you;
  $('uploadBtn').textContent = L.avatarBtn;
  $('backBtn').textContent = L.backBtn;
  $('textInput').placeholder = L.typePh;
  $('chInput').placeholder = L.chatPh;
  $('videoStatus').textContent = L.videoConnected;
  $('tapToPlayOverlay').textContent = L.tapToPlay;
  $('menuCamera').textContent = L.menuCamera;
  $('menuGallery').textContent = L.menuGallery;
  $('menuVideo').textContent = L.menuVideo;
  $('playlistTitle').textContent = L.playlistTitle;

  const curVoice = $('voiceSelect').value || 'woman';
  $('voiceSelect').innerHTML = '';
  L.voices.forEach(([v, label]) => {
    const o = document.createElement('option'); o.value = v; o.textContent = label;
    $('voiceSelect').appendChild(o);
  });
  $('voiceSelect').value = curVoice;

  populateLangSelect($('langA'), L.langs, 'ar');
  populateLangSelect($('langB'), L.langs, 'fr');
  populateLangSelect($('chLang'), L.langs, 'en');

  if (typeof updateTranslatorUI === 'function') updateTranslatorUI();
  if (typeof updateChTransUI === 'function') updateChTransUI();
  if (typeof renderPlaylist === 'function') renderPlaylist();
  if (typeof resetStatus === 'function') resetStatus();
}

function changeAuthLang(lang) {
  currentAuthLang = lang;
  localStorage.setItem('authLang', lang);
  const htmlRoot = document.getElementById('htmlRoot');
  htmlRoot.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
  htmlRoot.setAttribute('lang', lang);
  document.querySelectorAll('.lang-btn').forEach(btn => btn.classList.remove('active'));
  const activeBtn = Array.from(document.querySelectorAll('.lang-btn')).find(b => b.textContent.toLowerCase() === lang.toLowerCase());
  if (activeBtn) activeBtn.classList.add('active');
  const t = AUTH_TRANS[lang];
  document.getElementById('authTitle').textContent = isLoginMode ? t.loginTitle : t.registerTitle;
  document.getElementById('authEmail').placeholder = t.email;
  document.getElementById('authPassword').placeholder = t.pass;
  document.getElementById('authSubmitBtn').textContent = isLoginMode ? t.btnLogin : t.btnRegister;
  document.getElementById('authToggleBtn').textContent = isLoginMode ? t.toggleToReg : t.toggleToLogin;
  document.getElementById('authDivider').textContent = t.or;
  document.getElementById('btnAuthGoogle').textContent = '🌐 ' + t.google;
  document.getElementById('btnAuthGithub').textContent = '🐙 ' + t.github;
  document.getElementById('btnAuthTwitter').textContent = '🐦 ' + t.twitter;
  applyFullAppLanguage(lang);
}
function toggleAuthMode() { isLoginMode = !isLoginMode; changeAuthLang(currentAuthLang); document.getElementById('authError').textContent = ''; }
function showAuthError(msg) { document.getElementById('authError').textContent = msg; }
function handleEmailAuth() {
  const email = document.getElementById('authEmail').value;
  const password = document.getElementById('authPassword').value;
  if (!email || !password) return showAuthError("Please fill all fields");
  showAuthError(""); document.getElementById('authSubmitBtn').textContent = "...";
  if (isLoginMode) auth.signInWithEmailAndPassword(email, password).catch(err => { showAuthError(err.message); changeAuthLang(currentAuthLang); });
  else auth.createUserWithEmailAndPassword(email, password).catch(err => { showAuthError(err.message); changeAuthLang(currentAuthLang); });
}
function loginWithGoogle() { auth.signInWithRedirect(new firebase.auth.GoogleAuthProvider()).catch(err => showAuthError(err.message)); }
function loginWithGithub() { auth.signInWithRedirect(new firebase.auth.GithubAuthProvider()).catch(err => showAuthError(err.message)); }
function loginWithTwitter() { auth.signInWithRedirect(new firebase.auth.TwitterAuthProvider()).catch(err => showAuthError(err.message)); }
function logoutUser() { auth.signOut().then(() => window.location.reload()); }
auth.getRedirectResult().catch((e) => showAuthError(e.message));
auth.onAuthStateChanged(user => {
  const authOverlay = document.getElementById('authOverlay');
  const landingOverlay = document.getElementById('landingOverlay');
  if (user) {
    currentUser = user;
    authOverlay.style.display = 'none';
    landingOverlay.style.display = 'flex';
    initFriends().catch(() => {});
  } else {
    currentUser = null;
    authOverlay.style.display = 'flex';
    landingOverlay.style.display = 'none';
    teardownFriends();
  }
});

const BASE_SERVER_URL = "https://chat-core-tts.onrender.com";
const SERVER_URL = BASE_SERVER_URL + "/chat";
const TTS_URL = BASE_SERVER_URL + "/tts";
const ROOM_CREATE_URL = BASE_SERVER_URL + "/rooms/create";
const TRANSCRIBE_URL = BASE_SERVER_URL + "/transcribe";
const WS_BASE = BASE_SERVER_URL.replace('https://', 'wss://').replace('http://', 'ws://');
const REQUEST_TIMEOUT_MS = 60000;
const SESSION_ID = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()));
const LONG_RECORD_CHUNK_MS = 5 * 60 * 1000;
const LONG_RECORD_SILENCE_MS = 3000;

function wakeServer() { try { fetch(BASE_SERVER_URL + '/health', { mode: 'no-cors', cache: 'no-store' }).catch(() => {}); } catch (e) {} }
wakeServer();

const $ = id => document.getElementById(id);
const chatEl = $('chat'), inputEl = $('textInput'), sendBtn = $('sendBtn'), stopAudioBtn = $('stopAudioBtn');
const micA = $('micA'), micB = $('micB'), remoteMicBtn = $('remoteMicBtn'), floatingMicBtn = $('floatingMicBtn'), toggleCamBtn = $('toggleCamBtn');
const langA = $('langA'), langB = $('langB');
const clearBtn = $('clearBtn'), statusEl = $('status'), backBtn = $('backBtn');
const avatarWrap = $('avatar-wrap'), avatarLogo = $('avatar-logo'), avatarVideo = $('avatar-video');
const topHeader = $('topHeader'), remoteBar = $('remoteBar'), roomCodeLabel = $('roomCodeLabel'), onlineCount = $('onlineCount');
const videoContainer = $('videoContainer'), remoteVideo = $('remoteVideo'), localVideo = $('localVideo'), closeVideoFullscreen = $('closeVideoFullscreen'), tapToPlayOverlay = $('tapToPlayOverlay');
const imagePreviewContainer = $('imagePreviewContainer'), imagePreview = $('imagePreview'), cancelImageBtn = $('cancelImageBtn');
const mediaBtn = $('mediaBtn'), actionMenu = $('actionMenu'), menuCamera = $('menuCamera'), menuGallery = $('menuGallery'), menuVideo = $('menuVideo');
const cameraUpload = $('cameraUpload'), galleryUpload = $('galleryUpload'), videoUpload = $('videoUpload'), audioUpload = $('audioUpload');
const musicBtn = $('musicBtn'), musicMenu = $('musicMenu'), musicList = $('musicList'), bgAudio = $('bgAudio');
const uploadBtn = $('uploadBtn'), videoAvatarUpload = $('videoAvatarUpload'), removeAvatarBtn = $('removeAvatarBtn'), closeFullscreen = $('closeFullscreen');
const transToggleBtnRoom = $('transToggleBtnRoom'), transToggleBtnLocal = $('transToggleBtnLocal'), voiceSelect = $('voiceSelect');
const callOverlay = $('callOverlay');

$('btnLogout').addEventListener('click', logoutUser);

let appMode = 'none';
let isSending = false, isCompressing = false, isTranslatorMode = true;
let currentAudio = null, attachedImageBase64 = null, attachedFileText = null, currentSpeechId = 0, isBotTalking = false;
let ws = null, wsReconnectTimer = null, pingInterval = null, myName = 'User', myLang = 'ar', currentRoomCode = '', shouldReconnect = false, hasJoinedOnce = false;
let pc = null, localStream = null, iceCandidatesQueue = [];
let isCameraOn = true, isWebRtcMicOn = true, callWithVideo = true;
let playlist = [], currentSongIndex = -1, currentAvatarObjectUrl = null;
let localRecorder = null, localStreamMic = null, localChunks = [], localStartTime = 0, isLocalProcessing = false;
let isManualTranslating = false, audioRecorder = null, translationAudioCtx = null;
let myIsCaller = false, _rtcInitiated = false;
let currentIncomingCall = null, outgoingCallDocId = null, outgoingCallUnsub = null, ringtoneAudio = null;

const UI_ELEMENTS = ['topHeader', 'extraControls', 'chatContainer', 'inputRow', 'status', 'avatar-wrap'];
function showAppUI() {
  UI_ELEMENTS.forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = (id === 'inputRow' || id === 'chatContainer' || id === 'topHeader' || id === 'extraControls' || id === 'avatar-wrap') ? 'flex' : 'block';
  });
}

$('playerLang').addEventListener('change', (e) => {
  myLang = e.target.value;
  localStorage.setItem('myChatLang', myLang);
});
myLang = localStorage.getItem('myChatLang') || 'ar';
$('playerLang').value = myLang;

function updateTranslatorUI() {
  const textRoom = isTranslatorMode ? '🌐 ON' : '🌐 OFF';
  const textLocal = uiT(isTranslatorMode ? 'transOn' : 'transOff');
  if (transToggleBtnRoom) { transToggleBtnRoom.textContent = textRoom; transToggleBtnRoom.classList.toggle('active', isTranslatorMode); }
  if (transToggleBtnLocal) { transToggleBtnLocal.textContent = textLocal; transToggleBtnLocal.classList.toggle('active', isTranslatorMode); }
  if (remoteMicBtn && appMode === 'remote') {
    if (isTranslatorMode) {
      remoteMicBtn.style.background = isManualTranslating ? '#ef4444' : 'linear-gradient(135deg, #11998e, #38ef7d)';
      remoteMicBtn.classList.toggle('recording', isManualTranslating);
    } else {
      remoteMicBtn.style.background = isWebRtcMicOn ? 'linear-gradient(135deg, #11998e, #38ef7d)' : '#ef4444';
      remoteMicBtn.classList.remove('recording');
    }
  }
  if (floatingMicBtn) {
    floatingMicBtn.classList.toggle('recording', isManualTranslating || (!isTranslatorMode && !isWebRtcMicOn));
    floatingMicBtn.style.background = (isManualTranslating || (!isTranslatorMode && !isWebRtcMicOn)) ? '#ef4444' : 'linear-gradient(135deg, #11998e, #38ef7d)';
  }
}

function setTranslatorMode(isOn) {
  isTranslatorMode = isOn;
  updateTranslatorUI();
  if (appMode === 'remote') {
    if (isOn) {
      if (isManualTranslating) stopManualTranslation();
      if (localStream) localStream.getAudioTracks().forEach(t => t.enabled = false);
      isWebRtcMicOn = false;
    } else {
      if (isManualTranslating) stopManualTranslation();
      if (localStream) localStream.getAudioTracks().forEach(t => t.enabled = true);
      isWebRtcMicOn = true;
    }
  }
  resetStatus();
}
if (transToggleBtnRoom) transToggleBtnRoom.addEventListener('click', () => setTranslatorMode(!isTranslatorMode));
if (transToggleBtnLocal) transToggleBtnLocal.addEventListener('click', () => setTranslatorMode(!isTranslatorMode));

function setStatus(s) { statusEl.textContent = s; }
function resetStatus() {
  if (appMode === 'remote') {
    if (isTranslatorMode) setStatus(isManualTranslating ? '🎤 ...' : uiT('ready'));
    else setStatus(uiT('ready'));
  } else {
    setStatus(uiT('ready'));
  }
}
function setBusy(busy) { isSending = busy; sendBtn.disabled = busy || isCompressing; }
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

function addMsg(text, className, lang, imageBase64 = null) {
  const div = document.createElement('div');
  div.className = 'msg ' + className;
  div.setAttribute('dir', 'auto');
  const displayLang = lang ? String(lang).toUpperCase() : 'AUTO';
  if (displayLang !== 'AUTO' || className === 'user-b' || className === 'user-a') {
    const tag = document.createElement('span'); tag.className = 'lang-tag'; tag.textContent = displayLang;
    div.appendChild(tag);
  }
  if (imageBase64) {
    const img = document.createElement('img');
    img.src = imageBase64;
    img.style.cssText = 'max-width:150px; border-radius:8px; display:block; margin-top:5px; border:2px solid rgba(255,255,255,0.2); cursor:pointer;';
    img.onclick = (e) => { e.stopPropagation(); window.open(imageBase64, '_blank'); };
    div.appendChild(img);
  }
  if (text) {
    div.insertAdjacentHTML('beforeend', escapeHtml(text).replace(/\n/g, '<br>'));
    div.addEventListener('click', () => {
      if (isSending || appMode === 'remote') return;
      if (div.classList.contains('playing')) {
        stopAudio();
        div.classList.remove('playing');
      } else {
        document.querySelectorAll('.msg.playing').forEach(m => m.classList.remove('playing'));
        div.classList.add('playing');
        speak(text, lang || langA.value);
      }
    });
  }
  chatEl.appendChild(div);
  chatEl.scrollTop = chatEl.scrollHeight;
}

function unlockAudio() {
  if ('speechSynthesis' in window) { try { speechSynthesis.speak(new SpeechSynthesisUtterance('')); } catch (e) {} }
  try { const ctx = new (window.AudioContext || window.webkitAudioContext)(); if (ctx.state === 'suspended') ctx.resume(); } catch (e) {}
}
document.body.addEventListener('click', unlockAudio, { once: true });

function fetchWithTimeout(url, options, timeoutMs) {
  const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), timeoutMs);
  return fetch(url, { ...options, signal: controller.signal }).finally(() => clearTimeout(timer));
}
function langNameFor(code) { return { 'ar': 'Arabic', 'en': 'English', 'fr': 'French', 'de': 'German', 'tr': 'Turkish', 'it': 'Italian', 'zh': 'Chinese', 'ru': 'Russian', 'es': 'Spanish', 'pt': 'Portuguese', 'nl': 'Dutch', 'no': 'Norwegian' }[code] || 'English'; }
function localeFor(code) { return { 'ar': 'ar', 'en': 'en-US', 'fr': 'fr-FR', 'de': 'de-DE', 'tr': 'tr-TR', 'it': 'it-IT', 'zh': 'zh-CN', 'ru': 'ru-RU', 'es': 'es-ES', 'pt': 'pt-PT', 'nl': 'nl-NL', 'no': 'no-NO' }[code] || 'en-US'; }
function cleanTextForTTS(text) {
  if (!text) return "";
  return text.replace(/[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F1E0}-\u{1F1FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1F900}-\u{1F9FF}\u{1F018}-\u{1F270}\u{238C}-\u{2454}\u{20D0}-\u{20FF}\u{FE0F}]/gu, '')
    .replace(/[*_#`~|\\\/<>()\[\]{}«»"']/g, ' ').replace(/\s+/g, ' ').trim();
}
function compressImage(base64Str, maxWidth = 800, quality = 0.7) {
  return new Promise((resolve) => {
    const img = new Image(); img.src = base64Str;
    img.onload = () => {
      const canvas = document.createElement('canvas'); let width = img.width, height = img.height;
      if (width > maxWidth) { height = Math.round((height * maxWidth) / width); width = maxWidth; }
      canvas.width = width; canvas.height = height;
      canvas.getContext('2d').drawImage(img, 0, 0, width, height);
      resolve(canvas.toDataURL('image/jpeg', quality));
    };
    img.onerror = () => resolve(base64Str);
  });
}

function setModeUI(mode) {
  appMode = mode;
  UI_ELEMENTS.forEach(id => document.getElementById(id).style.display = 'none');
  remoteBar.style.display = 'none'; remoteMicBtn.style.display = 'none'; toggleCamBtn.style.display = 'none';
  mediaBtn.style.display = 'none'; musicBtn.style.display = 'none';
  uploadBtn.style.display = 'none'; voiceSelect.style.display = 'none';
  videoContainer.style.display = 'none';
  $('friendSection').style.display = 'none'; micA.style.display = 'none'; micB.style.display = 'none';
  tapToPlayOverlay.style.display = 'none';

  if (mode === 'local') {
    document.body.classList.remove('remote-mode');
    showAppUI();
    mediaBtn.style.display = 'flex'; musicBtn.style.display = 'flex';
    uploadBtn.style.display = 'inline-block'; voiceSelect.style.display = 'inline-block';
    if (transToggleBtnLocal) transToggleBtnLocal.style.display = 'inline-block';
    if (transToggleBtnRoom) transToggleBtnRoom.style.display = 'none';
    $('friendSection').style.display = 'flex'; micA.style.display = 'flex'; micB.style.display = 'flex';
  } else if (mode === 'remote') {
    document.body.classList.add('remote-mode');
    showAppUI();
    remoteBar.style.display = 'flex'; remoteMicBtn.style.display = 'flex'; toggleCamBtn.style.display = 'flex';
    mediaBtn.style.display = 'flex'; voiceSelect.style.display = 'inline-block';
    if (transToggleBtnLocal) transToggleBtnLocal.style.display = 'none';
    if (transToggleBtnRoom) transToggleBtnRoom.style.display = 'block';
  }
  updateTranslatorUI();
}

$('btnLocal').addEventListener('click', () => {
  $('landingOverlay').style.display = 'none';
  isTranslatorMode = true;
  setModeUI('local');
  resetStatus();
});

$('btnRemote').addEventListener('click', async () => {
  $('landingOverlay').style.display = 'none';
  $('remoteJoinOverlay').style.display = 'flex';
  applyFriendsLang();
  renderFriendsUI();
  if (!friendsReady) {
    setFrMsg(frT('wait'));
    try { await initFriends(); setFrMsg(''); } catch (e) { setFrMsg(frErrText(e)); }
  } else {
    setFrMsg('');
  }
});

$('backToLandingBtn').addEventListener('click', () => {
  $('remoteJoinOverlay').style.display = 'none';
  $('landingOverlay').style.display = 'flex';
});

async function cleanupAll() {
  if (isManualTranslating) stopManualTranslation();
  if (localRecorder && localRecorder.state === 'recording') localRecorder.stop();
  stopAudio();
  if (appMode === 'remote') {
    shouldReconnect = false; if (wsReconnectTimer) clearTimeout(wsReconnectTimer); stopPing(); if (ws) ws.close();
    if (localStream) { localStream.getTracks().forEach(t => t.stop()); localStream = null; }
    if (pc) { pc.close(); pc = null; }
    iceCandidatesQueue = []; videoContainer.style.display = 'none'; document.body.classList.remove('video-maximized');
    remoteVideo.srcObject = null; localVideo.srcObject = null;
    appMode = 'none'; setModeUI('none');
    chatEl.innerHTML = ''; currentRoomCode = '';
    $('remoteJoinOverlay').style.display = 'flex';
  } else {
    chatEl.innerHTML = ''; appMode = 'none'; setModeUI('none');
    $('landingOverlay').style.display = 'flex';
  }
}
backBtn.addEventListener('click', cleanupAll);

tapToPlayOverlay.addEventListener('click', () => {
  remoteVideo.muted = false;
  remoteVideo.play().then(() => { tapToPlayOverlay.style.display = 'none'; }).catch(e => console.log(e));
});
videoContainer.addEventListener('click', (e) => { if (e.target === closeVideoFullscreen || closeVideoFullscreen.contains(e.target) || e.target === tapToPlayOverlay) return; document.body.classList.toggle('video-maximized'); });
localVideo.addEventListener('click', (e) => { e.stopPropagation(); });
closeVideoFullscreen.addEventListener('click', (e) => { e.stopPropagation(); document.body.classList.remove('video-maximized'); });

langA.addEventListener('change', () => {
  if (appMode === 'remote') {
    myLang = langA.value;
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'change_lang', lang: myLang }));
  }
});

avatarWrap.addEventListener('click', (e) => { if (e.target === closeFullscreen || closeFullscreen.contains(e.target) || e.target === removeAvatarBtn) return; avatarWrap.classList.toggle('fullscreen'); });
closeFullscreen.addEventListener('click', (e) => { e.stopPropagation(); avatarWrap.classList.remove('fullscreen'); });
clearBtn.addEventListener('click', () => { chatEl.innerHTML = ''; stopAudio(); });
stopAudioBtn.addEventListener('click', () => { stopAudio(); if (isManualTranslating) stopManualTranslation(); if (localRecorder && localRecorder.state === 'recording') localRecorder.stop(); });

toggleCamBtn.addEventListener('click', () => {
  isCameraOn = !isCameraOn;
  toggleCamBtn.classList.toggle('off', !isCameraOn);
  if (localStream) {
    const videoTrack = localStream.getVideoTracks()[0];
    if (videoTrack) videoTrack.enabled = isCameraOn;
  }
});

async function startVideoCall(isCaller = false, enableVideo = true) {
  if (!localStream) {
    try {
      localStream = await navigator.mediaDevices.getUserMedia({
        video: enableVideo,
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1, sampleRate: 48000 }
      });
      if (enableVideo && localStream.getVideoTracks().length > 0) {
        localVideo.srcObject = localStream;
        videoContainer.style.display = 'block';
        isCameraOn = true; toggleCamBtn.classList.remove('off');
      } else {
        videoContainer.style.display = 'none';
        isCameraOn = false; toggleCamBtn.classList.add('off');
      }
      isWebRtcMicOn = !isTranslatorMode;
      localStream.getAudioTracks().forEach(t => t.enabled = isWebRtcMicOn);
      resetStatus();
    } catch (err) {
      addMsg('⚠️', 'bot');
      return;
    }
  }
  if (!pc) {
    const iceServers = [
      { urls: 'stun:stun.relay.metered.ca:80' },
      { urls: 'turn:global.relay.metered.ca:80', username: '4201486c5fb862688f36878e', credential: 'r55gTJrk5t/MiLew' },
      { urls: 'turn:global.relay.metered.ca:443', username: '4201486c5fb862688f36878e', credential: 'r55gTJrk5t/MiLew' }
    ];
    pc = new RTCPeerConnection({ iceServers });
    localStream.getTracks().forEach(track => pc.addTrack(track, localStream));
    pc.ontrack = (event) => {
      remoteVideo.srcObject = event.streams[0];
      if (event.streams[0].getVideoTracks().length > 0) videoContainer.style.display = 'block';
      remoteVideo.play().catch(() => { tapToPlayOverlay.style.display = 'flex'; });
    };
    pc.onicecandidate = (event) => {
      if (event.candidate && ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'rtc-ice', candidate: event.candidate }));
      }
    };
    pc.oniceconnectionstatechange = () => {
      if (pc.iceConnectionState === 'failed' || pc.iceConnectionState === 'disconnected') {
        pc.restartIce();
        if (isCaller) pc.createOffer({ iceRestart: true }).then(offer => { pc.setLocalDescription(offer); ws.send(JSON.stringify({ type: 'rtc-offer', offer })); });
      }
    };
  }
  if (isCaller) {
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    ws.send(JSON.stringify({ type: 'rtc-offer', offer }));
  }
}

async function toggleLocalMic(speaker) {
  if (isLocalProcessing) return;
  unlockAudio();

  if (localRecorder && localRecorder.state === 'recording') {
    localRecorder.stop();
    micA.classList.remove('recording'); micB.classList.remove('recording');
    return;
  }
  if (localRecorder) { try { localRecorder.stop(); } catch (e) {} }

  const lang = speaker === 'A' ? langA.value : langB.value;
  const targetLang = speaker === 'A' ? langB.value : langA.value;
  const btn = speaker === 'A' ? micA : micB;

  try {
    localStreamMic = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1, sampleRate: 48000 }
    });
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const source = audioCtx.createMediaStreamSource(localStreamMic);
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    const rmsBuffer = new Float32Array(analyser.fftSize);
    let rmsMax = 0, silenceStart = Date.now(), noiseFloor = 0, calibrationCount = 0;

    const calibrationInterval = setInterval(() => {
      try {
        analyser.getFloatTimeDomainData(rmsBuffer);
        let sum = 0; for (let i = 0; i < rmsBuffer.length; i++) sum += rmsBuffer[i] * rmsBuffer[i];
        noiseFloor += Math.sqrt(sum / rmsBuffer.length);
        calibrationCount++;
        if (calibrationCount >= 10) { noiseFloor = Math.min(noiseFloor / calibrationCount, 0.05); clearInterval(calibrationInterval); }
      } catch (e) {}
    }, 100);

    const intervalId = setInterval(() => {
      try {
        analyser.getFloatTimeDomainData(rmsBuffer);
        let sum = 0; for (let i = 0; i < rmsBuffer.length; i++) sum += rmsBuffer[i] * rmsBuffer[i];
        const rms = Math.sqrt(sum / rmsBuffer.length);
        if (rms > rmsMax) rmsMax = rms;
        const threshold = Math.max(0.02, noiseFloor + 0.015);
        if (rms > threshold) silenceStart = Date.now();
        else if (Date.now() - silenceStart > LONG_RECORD_SILENCE_MS && localRecorder && localRecorder.state === 'recording') {
          localRecorder.stop();
        }
      } catch (e) {}
    }, 100);

    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : 'audio/webm';
    localRecorder = new MediaRecorder(localStreamMic, { mimeType });
    localChunks = [];
    localRecorder.ondataavailable = e => { if (e.data.size > 0) localChunks.push(e.data); };

    localRecorder.onstop = async () => {
      clearInterval(intervalId); clearInterval(calibrationInterval);
      if (localStreamMic) localStreamMic.getTracks().forEach(t => t.stop());
      try { if (audioCtx.state !== 'closed') await audioCtx.close(); } catch (e) {}

      const durationMs = Date.now() - localStartTime;
      if (durationMs < 800 || rmsMax < 0.005) {
        isLocalProcessing = false; unlockMics();
        return;
      }

      const blob = new Blob(localChunks, { type: localRecorder.mimeType });
      const formData = new FormData();
      formData.append('file', blob, 'audio.webm');
      formData.append('target_lang', targetLang);
      formData.append('language', lang);
      formData.append('duration_ms', String(durationMs));

      try {
        const res = await fetch(TRANSCRIBE_URL, { method: 'POST', body: formData });
        if (res.ok) {
          const data = await res.json();
          if (data.original && data.original.length > 1) {
            addMsg(data.original, speaker === 'A' ? 'user-a' : 'user-b', lang);
            if (isTranslatorMode) {
              if (data.translated) { addMsg(`↳ ${data.translated}`, 'bot', targetLang); speak(data.translated, targetLang); }
            } else {
              ask(data.original, lang, targetLang, speaker);
            }
          }
        }
      } catch (e) {}

      isLocalProcessing = false; unlockMics();
    };

    localRecorder.start(1000);
    localStartTime = Date.now();
    btn.classList.add('recording');
    micA.disabled = speaker !== 'A'; micB.disabled = speaker !== 'B';
    setStatus('🎤 ...');
  } catch (e) {
    isLocalProcessing = false; unlockMics();
  }
}
function unlockMics() {
  micA.disabled = false; micB.disabled = false;
  micA.classList.remove('recording'); micB.classList.remove('recording');
  resetStatus();
}
micA.addEventListener('click', () => toggleLocalMic('A'));
micB.addEventListener('click', () => toggleLocalMic('B'));

async function toggleRemoteMic() {
  if (isTranslatorMode) {
    if (isManualTranslating) stopManualTranslation();
    else startManualTranslation();
    return;
  }
  isWebRtcMicOn = !isWebRtcMicOn;
  if (localStream) localStream.getAudioTracks().forEach(t => t.enabled = isWebRtcMicOn);
  updateTranslatorUI();
  resetStatus();
}
remoteMicBtn.addEventListener('click', toggleRemoteMic);
floatingMicBtn.addEventListener('click', toggleRemoteMic);

async function startManualTranslation() {
  if (isManualTranslating) return;
  try {
    const transStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1, sampleRate: 48000 }
    });
    const rawTrack = transStream.getAudioTracks()[0];
    translationAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const source = translationAudioCtx.createMediaStreamSource(new MediaStream([rawTrack]));
    const hp = translationAudioCtx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 80;
    const analyser = translationAudioCtx.createAnalyser(); analyser.fftSize = 512;
    const destination = translationAudioCtx.createMediaStreamDestination();
    source.connect(hp); hp.connect(analyser); analyser.connect(destination);

    const filteredTrack = destination.stream.getAudioTracks()[0];
    const rmsBuffer = new Float32Array(analyser.fftSize);
    let rmsMax = 0, silenceStart = Date.now(), chunkStartTime = Date.now(), noiseFloor = 0, calibrationCount = 0;

    const calibrationInterval = setInterval(() => {
      try {
        analyser.getFloatTimeDomainData(rmsBuffer);
        let sum = 0; for (let i = 0; i < rmsBuffer.length; i++) sum += rmsBuffer[i] * rmsBuffer[i];
        noiseFloor += Math.sqrt(sum / rmsBuffer.length);
        calibrationCount++;
        if (calibrationCount >= 10) { noiseFloor = Math.min(noiseFloor / calibrationCount, 0.05); clearInterval(calibrationInterval); }
      } catch (e) {}
    }, 100);

    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : 'audio/webm';
    const startNewChunk = () => {
      let chunks = [];
      audioRecorder = new MediaRecorder(new MediaStream([filteredTrack]), { mimeType });
      audioRecorder.ondataavailable = e => { if (e.data.size > 0) chunks.push(e.data); };
      audioRecorder.onstop = async () => {
        const durationMs = Date.now() - chunkStartTime;
        if (chunks.length === 0 || durationMs < 800 || rmsMax < 0.005) return;
        const blob = new Blob(chunks, { type: mimeType });
        const formData = new FormData();
        formData.append('file', blob, 'audio.webm');
        formData.append('target_lang', myLang);
        formData.append('language', myLang);
        formData.append('duration_ms', String(durationMs));
        try {
          const res = await fetch(TRANSCRIBE_URL, { method: 'POST', body: formData });
          if (res.ok) {
            const data = await res.json();
            if (data.original && data.original.length > 1) {
              addMsg(data.original, 'user-a', myLang);
              sendRemoteMessage(data.original);
            }
          }
        } catch (e) {}
      };
      audioRecorder.start(1000);
      chunkStartTime = Date.now(); rmsMax = 0; silenceStart = Date.now();
    };
    startNewChunk();

    const vadInterval = setInterval(() => {
      if (!isManualTranslating) return;
      try {
        analyser.getFloatTimeDomainData(rmsBuffer);
        let sum = 0; for (let i = 0; i < rmsBuffer.length; i++) sum += rmsBuffer[i] * rmsBuffer[i];
        const rms = Math.sqrt(sum / rmsBuffer.length);
        const threshold = Math.max(0.02, noiseFloor + 0.015);
        if (rms > threshold) { if (rms > rmsMax) rmsMax = rms; silenceStart = Date.now(); }
        else if (Date.now() - silenceStart > LONG_RECORD_SILENCE_MS && audioRecorder && audioRecorder.state === 'recording') {
          audioRecorder.stop();
          setTimeout(() => { if (isManualTranslating) startNewChunk(); }, 200);
        }
        if (Date.now() - chunkStartTime > LONG_RECORD_CHUNK_MS && audioRecorder && audioRecorder.state === 'recording') {
          audioRecorder.stop();
          setTimeout(() => { if (isManualTranslating) startNewChunk(); }, 200);
        }
      } catch (e) {}
    }, 200);

    isManualTranslating = true;
    updateTranslatorUI();
    setStatus('🎤 ...');
    window._vadInterval = vadInterval;
    window._rawTrack = rawTrack;
    window._calibrationInterval = calibrationInterval;
  } catch (e) {}
}

function stopManualTranslation() {
  if (!isManualTranslating) return;
  isManualTranslating = false;
  if (window._vadInterval) { clearInterval(window._vadInterval); window._vadInterval = null; }
  if (window._calibrationInterval) { clearInterval(window._calibrationInterval); window._calibrationInterval = null; }
  if (window._rawTrack) { try { window._rawTrack.stop(); } catch (e) {} window._rawTrack = null; }
  if (audioRecorder && audioRecorder.state === 'recording') audioRecorder.stop();
  try { if (translationAudioCtx && translationAudioCtx.state !== 'closed') translationAudioCtx.close(); } catch (e) {}
  translationAudioCtx = null;
  updateTranslatorUI();
}

sendBtn.addEventListener('click', () => {
  const t = inputEl.value.trim();
  if (appMode === 'remote') {
    if (t) { addMsg(t, 'user-a', myLang); sendRemoteMessage(t); inputEl.value = ''; }
  } else {
    if (t || attachedImageBase64) { addMsg(t, 'user-a', langA.value); ask(t, langA.value, langB.value, 'A'); inputEl.value = ''; }
  }
});
inputEl.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); if (!sendBtn.disabled) sendBtn.click(); } });

function buildSystemPrompt(targetLang, sourceLang, isImage = false) {
  if (isImage) {
    return `Describe this image in detail in ${langNameFor(sourceLang)}, then translate your description to ${langNameFor(targetLang)}. Format: [Original description in ${langNameFor(sourceLang)}] ||| [Translation in ${langNameFor(targetLang)}]`;
  }
  if (isTranslatorMode) {
    return `You are an expert expressive translator specializing in Arabic dialects and conversational language. Translate the following text from ${langNameFor(sourceLang)} to ${langNameFor(targetLang)}. Preserve the tone, emotion, and conversational style. Add proper punctuation and formatting to make the text natural and readable. Output ONLY the translated text.`;
  }
  return `You are Chat-Core, a helpful assistant with deep knowledge of Arabic dialects and expressive language. You must reply ONLY in ${langNameFor(targetLang)}. Use natural, conversational tone with proper punctuation and formatting. Never use any other language.`;
}

async function ask(text, sourceLang, targetLang, speaker, isImage = false) {
  if (isSending) return;
  setBusy(true); setStatus('...');
  const messages = [{ role: 'system', content: buildSystemPrompt(targetLang, sourceLang, isImage) }];
  let finalText = text || '';
  if (attachedFileText) finalText += "\n\nFile Content:\n" + attachedFileText;
  let userContent = finalText;
  if (attachedImageBase64) {
    userContent = [
      { type: "text", text: finalText || "Describe this image in detail." },
      { type: "image_url", image_url: { url: attachedImageBase64 } }
    ];
  }
  messages.push({ role: 'user', content: userContent });

  try {
    const res = await fetchWithTimeout(SERVER_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages, is_vision: attachedImageBase64 != null, is_translation: isTranslatorMode, session_id: SESSION_ID })
    }, REQUEST_TIMEOUT_MS);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);

    let replyText = (data.reply || '').trim();
    if (isImage && replyText.includes('|||')) {
      const parts = replyText.split('|||');
      addMsg(parts[0].trim(), speaker === 'A' ? 'user-a' : 'user-b', sourceLang, attachedImageBase64);
      addMsg(`↳ ${parts[1].trim()}`, 'bot', targetLang);
      speak(parts[1].trim(), targetLang);
    } else {
      addMsg(replyText, isTranslatorMode ? (speaker === 'A' ? 'user-b' : 'user-a') : 'user-b', targetLang || 'AUTO', isImage ? attachedImageBase64 : null);
      resetStatus();
      speak(replyText, targetLang || langA.value);
    }
    attachedImageBase64 = null; attachedFileText = null; imagePreviewContainer.style.display = 'none';
  } catch (e) { addMsg('⚠️ ' + e.message, 'bot'); } finally { setBusy(false); resetStatus(); }
}

uploadBtn.addEventListener('click', () => { videoAvatarUpload.value = ''; videoAvatarUpload.click(); });
videoAvatarUpload.addEventListener('change', (e) => {
  const file = e.target.files[0]; if (!file) return;
  if (currentAvatarObjectUrl) URL.revokeObjectURL(currentAvatarObjectUrl);
  currentAvatarObjectUrl = URL.createObjectURL(file);
  avatarLogo.style.display = 'none'; avatarVideo.style.display = 'block'; avatarVideo.src = currentAvatarObjectUrl;
  if (isBotTalking) avatarVideo.play().catch(() => {});
  removeAvatarBtn.style.display = 'flex';
});
removeAvatarBtn.addEventListener('click', (e) => {
  e.stopPropagation(); avatarVideo.pause(); avatarVideo.removeAttribute('src'); avatarVideo.load();
  avatarVideo.style.display = 'none'; avatarLogo.style.display = 'block'; removeAvatarBtn.style.display = 'none';
  if (currentAvatarObjectUrl) { URL.revokeObjectURL(currentAvatarObjectUrl); currentAvatarObjectUrl = null; }
});
mediaBtn.addEventListener('click', (e) => { e.stopPropagation(); musicMenu.style.display = 'none'; if (actionMenu.style.display === 'flex') actionMenu.style.display = 'none'; else { const rect = mediaBtn.getBoundingClientRect(); actionMenu.style.display = 'flex'; actionMenu.style.bottom = (window.innerHeight - rect.top + 10) + 'px'; actionMenu.style.left = Math.max(10, rect.left - 50) + 'px'; } });
musicBtn.addEventListener('click', (e) => { e.stopPropagation(); actionMenu.style.display = 'none'; if (musicMenu.style.display === 'block') musicMenu.style.display = 'none'; else { const rect = musicBtn.getBoundingClientRect(); musicMenu.style.display = 'block'; musicMenu.style.bottom = (window.innerHeight - rect.top + 10) + 'px'; musicMenu.style.left = Math.max(10, rect.left - 80) + 'px'; } });
document.addEventListener('click', (e) => { if (!actionMenu.contains(e.target) && e.target !== mediaBtn) actionMenu.style.display = 'none'; if (!musicMenu.contains(e.target) && e.target !== musicBtn) musicMenu.style.display = 'none'; });
menuCamera.addEventListener('click', () => { actionMenu.style.display = 'none'; cameraUpload.value = ''; cameraUpload.click(); });
menuGallery.addEventListener('click', () => { actionMenu.style.display = 'none'; galleryUpload.value = ''; galleryUpload.click(); });
menuVideo.addEventListener('click', () => { actionMenu.style.display = 'none'; videoUpload.value = ''; videoUpload.click(); });

videoUpload.addEventListener('change', async (e) => {
  const file = e.target.files[0]; if (!file) return;
  if (appMode === 'remote') return;
  if (file.size > 100 * 1024 * 1024) return;
  const targetLang = langB.value;
  setBusy(true);
  const formData = new FormData(); formData.append('file', file); formData.append('target_lang', targetLang); formData.append('language', langA.value); formData.append('duration_ms', '10000');
  try {
    const res = await fetchWithTimeout(TRANSCRIBE_URL, { method: 'POST', body: formData }, 300000);
    if (res.ok) {
      const data = await res.json();
      if (data.original) addMsg(data.original, 'user-b', 'AUTO');
      if (data.translated && data.translated !== data.original) addMsg(data.translated, 'bot', targetLang);
    }
  } catch (err) { addMsg('⚠️ ' + err.message, 'bot'); } finally { setBusy(false); e.target.value = ''; resetStatus(); }
});

async function handleImage(e) {
  const file = e.target.files[0]; if (!file) return;
  isCompressing = true; sendBtn.disabled = true;
  const reader = new FileReader();
  reader.onload = async ev => {
    const compressed = await compressImage(ev.target.result);
    if (appMode === 'remote') {
      if (ws && ws.readyState === WebSocket.OPEN) { ws.send(JSON.stringify({ type: 'chat_media', media_type: 'image', data: compressed })); addMsg('', 'user-a', myLang, compressed); }
      isCompressing = false; sendBtn.disabled = isSending;
    } else {
      attachedFileText = null; attachedImageBase64 = compressed;
      imagePreview.src = attachedImageBase64; imagePreviewContainer.style.display = 'flex';
      isCompressing = false; sendBtn.disabled = isSending;
    }
  };
  reader.readAsDataURL(file);
}
galleryUpload.addEventListener('change', handleImage);
cameraUpload.addEventListener('change', handleImage);
cancelImageBtn.addEventListener('click', (e) => { e.stopPropagation(); attachedImageBase64 = null; attachedFileText = null; imagePreviewContainer.style.display = 'none'; });

audioUpload.addEventListener('change', (e) => {
  const files = e.target.files;
  for (let i = 0; i < files.length; i++) playlist.push({ name: files[i].name, url: URL.createObjectURL(files[i]) });
  renderPlaylist(); e.target.value = '';
});
function renderPlaylist() {
  musicList.innerHTML = '';
  const stopBtn = document.createElement('div'); stopBtn.className = 'music-item stop-btn'; stopBtn.textContent = uiT('stopMusic'); stopBtn.onclick = stopMusic; musicList.appendChild(stopBtn);
  const pauseBtn = document.createElement('div'); pauseBtn.className = 'music-item pause-btn'; pauseBtn.textContent = bgAudio.paused ? uiT('playMusic') : uiT('pauseMusic');
  pauseBtn.onclick = (e) => { e.stopPropagation(); if (bgAudio.src) { if (bgAudio.paused) bgAudio.play(); else bgAudio.pause(); renderPlaylist(); } }; musicList.appendChild(pauseBtn);
  const addBtn = document.createElement('div'); addBtn.className = 'music-item add-more'; addBtn.textContent = uiT('addMusic'); addBtn.onclick = () => { audioUpload.value = ''; audioUpload.click(); }; musicList.appendChild(addBtn);
  playlist.forEach((song, index) => {
    const div = document.createElement('div'); div.className = 'music-item';
    const name = document.createElement('span'); name.className = 'song-name'; name.textContent = song.name;
    const del = document.createElement('span'); del.className = 'delete-song'; del.textContent = '✕';
    del.onclick = (e) => { e.stopPropagation(); if (currentSongIndex === index) stopMusic(); playlist.splice(index, 1); if (currentSongIndex > index) currentSongIndex--; renderPlaylist(); };
    div.appendChild(name); div.appendChild(del);
    if (index === currentSongIndex && !bgAudio.paused) div.classList.add('active');
    div.onclick = () => { if (currentSongIndex === index && !bgAudio.paused) { bgAudio.pause(); renderPlaylist(); } else { currentSongIndex = index; bgAudio.src = playlist[index].url; bgAudio.play(); renderPlaylist(); } };
    musicList.appendChild(div);
  });
}
function stopMusic() { bgAudio.pause(); bgAudio.currentTime = 0; currentSongIndex = -1; renderPlaylist(); }
bgAudio.addEventListener('ended', () => { if (playlist.length > 0) { currentSongIndex = (currentSongIndex + 1) % playlist.length; bgAudio.src = playlist[currentSongIndex].url; bgAudio.play(); renderPlaylist(); } });
bgAudio.addEventListener('play', renderPlaylist); bgAudio.addEventListener('pause', renderPlaylist);

// ===== Messenger Friends, Chat & Direct Call =====
const FR_TEXT = {
  ar: { title: 'Messenger', myCode: 'كود الصداقة الخاص بك:', codePh: 'أدخل كود الصديق لإضافته', requests: 'طلبات الصداقة', list: 'المحادثات والأصدقاء', self: 'هذا كودك أنت 🙂', notfound: 'لا يوجد مستخدم بهذا الكود.', already: 'هذا الشخص صديقك بالفعل.', sent: '✅ تم إرسال طلب الصداقة.', empty: 'لا توجد محادثات بعد. أضف صديقاً بالكود بالأسفل للبدء.', accept: 'قبول', decline: 'رفض', rules: 'تعذر الوصول إلى قاعدة البيانات.', copied: 'تم نسخ الكود ✅', confirmRemove: 'حذف هذا الصديق؟', wait: 'جارٍ المزامنة...', ringing: 'جاري الاتصال بـ ', incomingVoice: 'مكالمة صوتية واردة...', incomingVideo: 'مكالمة فيديو واردة...', tapToChat: 'اضغط لفتح المحادثة' },
  fr: { title: 'Messenger', myCode: 'Votre code ami :', codePh: "Code d'un ami", requests: "Demandes d'ami", list: 'Discussions et amis', self: "C'est votre propre code 🙂", notfound: 'Aucun utilisateur avec ce code.', already: 'Déjà votre ami.', sent: '✅ Demande envoyée.', empty: 'Aucune discussion pour le moment.', accept: 'Accepter', decline: 'Refuser', rules: 'Base de données inaccessible.', copied: 'Code copié ✅', confirmRemove: 'Retirer cet ami ?', wait: 'Synchronisation...', ringing: 'Appel vers ', incomingVoice: 'Appel vocal entrant...', incomingVideo: 'Appel vidéo entrant...', tapToChat: 'Appuyez pour discuter' },
  en: { title: 'Messenger', myCode: 'Your friend code:', codePh: "Enter friend's code", requests: 'Friend requests', list: 'Chats & Friends', self: "That's your own code 🙂", notfound: 'No user with this code.', already: 'Already your friend.', sent: '✅ Friend request sent.', empty: 'No chats yet. Add a friend by code below to start.', accept: 'Accept', decline: 'Decline', rules: 'Cannot reach the database.', copied: 'Code copied ✅', confirmRemove: 'Remove this friend?', wait: 'Syncing...', ringing: 'Calling ', incomingVoice: 'Incoming voice call...', incomingVideo: 'Incoming video call...', tapToChat: 'Tap to open chat' }
};
const frT = k => (FR_TEXT[currentAuthLang] || FR_TEXT.ar)[k];
let friendsReady = false, friendsInitPromise = null, friendsUnsubs = [], myFriendCode = null;
let friendsCache = [], requestsCache = [];
let chatsByFriend = {}, chatOpenWith = null, chatUnsub = null, chatMsgsCache = [];
let chTranslateEnabled = true, chRecorder = null, chStream = null, chChunks = [];

const frMsgEl = $('frMsg');
function setFrMsg(t) { frMsgEl.textContent = t || ''; }
function myDisplayName() { return (currentUser && (currentUser.displayName || (currentUser.email || 'user').split('@')[0])) || 'User'; }
function genFriendCode() { const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; const bytes = new Uint8Array(8); crypto.getRandomValues(bytes); return Array.from(bytes, b => alphabet[b % alphabet.length]).join(''); }
function frErrText(e) { const c = e && e.code; if (c === 'permission-denied' || c === 'failed-precondition' || c === 'unavailable') return frT('rules'); return (e && e.message) || String(e); }

function applyFriendsLang() {
  $('frTitle').textContent = frT('title');
  $('frMyCodeLabel').textContent = frT('myCode');
  $('frAddInput').placeholder = frT('codePh');
  $('frReqTitle').textContent = frT('requests');
  $('frListTitle').textContent = frT('list');
}

function renderFriendsUI() {
  const badge = $('friendsBadge');
  const totalUnread = currentUser ? Object.values(chatsByFriend).reduce((n, c) => n + (c['unread_' + currentUser.uid] || 0), 0) : 0;
  const badgeCount = requestsCache.length + totalUnread;
  badge.style.display = badgeCount ? 'block' : 'none';
  badge.textContent = badgeCount;

  $('frRequestsBox').style.display = requestsCache.length ? 'block' : 'none';
  const reqEl = $('frRequests'); reqEl.innerHTML = '';
  requestsCache.forEach(r => {
    const row = document.createElement('div');
    row.style.cssText = 'display:flex; align-items:center; gap:8px; background:rgba(255,255,255,0.06); border-radius:10px; padding:8px 10px;';
    const n = document.createElement('span'); n.textContent = r.fromName || '?'; n.style.cssText = 'flex:1; font-size:13px; color:#fff;';
    const bAcc = document.createElement('button'); bAcc.className = 'icon-pill-btn'; bAcc.style.background = '#10b981'; bAcc.textContent = frT('accept'); bAcc.onclick = () => acceptRequest(r);
    const bDec = document.createElement('button'); bDec.className = 'icon-pill-btn'; bDec.style.background = '#475569'; bDec.textContent = frT('decline'); bDec.onclick = () => declineRequest(r);
    row.append(n, bAcc, bDec); reqEl.appendChild(row);
  });

  const sortedFriends = [...friendsCache].sort((a, b) => {
    const la = (chatsByFriend[a.uid] && chatsByFriend[a.uid].lastAt) || 0;
    const lb = (chatsByFriend[b.uid] && chatsByFriend[b.uid].lastAt) || 0;
    return lb - la;
  });

  const listEl = $('frList'); listEl.innerHTML = '';
  if (!sortedFriends.length) {
    const e = document.createElement('div'); e.textContent = frT('empty');
    e.style.cssText = 'font-size:13px; color:rgba(255,255,255,0.6); text-align:center; padding:26px 12px; line-height:1.6;';
    listEl.appendChild(e);
  }
  sortedFriends.forEach(f => {
    const item = document.createElement('div'); item.className = 'friend-item';
    const av = document.createElement('div'); av.className = 'friend-avatar';
    av.textContent = (f.name || '?').charAt(0).toUpperCase();
    av.onclick = () => openChat(f);
    av.style.cursor = 'pointer';

    const ch = chatsByFriend[f.uid];
    const un = (ch && currentUser) ? (ch['unread_' + currentUser.uid] || 0) : 0;

    const info = document.createElement('div'); info.className = 'friend-info';
    info.onclick = () => openChat(f);
    const nm = document.createElement('div'); nm.className = 'friend-name';
    nm.textContent = (f.name || '?') + (un ? ` (${un})` : '');
    const sub = document.createElement('div'); sub.className = 'friend-sub';
    sub.textContent = (ch && ch.lastMessage) ? ch.lastMessage : frT('tapToChat');
    info.append(nm, sub);

    const btnVoice = document.createElement('button'); btnVoice.className = 'icon-pill-btn';
    btnVoice.style.background = '#10b981'; btnVoice.textContent = '📞';
    btnVoice.onclick = () => callFriend(f, false);

    const btnVideo = document.createElement('button'); btnVideo.className = 'icon-pill-btn';
    btnVideo.style.background = '#3b82f6'; btnVideo.textContent = '📹';
    btnVideo.onclick = () => callFriend(f, true);

    const btnDel = document.createElement('button'); btnDel.className = 'icon-pill-btn';
    btnDel.style.background = 'rgba(239,68,68,0.35)'; btnDel.textContent = '✕';
    btnDel.onclick = () => removeFriend(f);

    item.append(av, info, btnVoice, btnVideo, btnDel);
    listEl.appendChild(item);
  });
  if (myFriendCode) $('frMyCode').textContent = myFriendCode;
}

async function ensureMyCode() {
  const uref = db.collection('users').doc(currentUser.uid);
  const snap = await uref.get();
  if (snap.exists && snap.data().code) { myFriendCode = snap.data().code; return; }
  for (let i = 0; i < 5; i++) {
    const code = genFriendCode(); const cref = db.collection('codes').doc(code);
    try {
      await db.runTransaction(async tx => {
        const c = await tx.get(cref);
        if (c.exists) throw new Error('taken');
        tx.set(cref, { uid: currentUser.uid, name: myDisplayName() });
        tx.set(uref, { code, name: myDisplayName() }, { merge: true });
      });
      myFriendCode = code; return;
    } catch (e) { if (e.message !== 'taken') throw e; }
  }
  throw new Error('Could not allocate a friend code');
}

function initFriends() {
  if (friendsReady) return Promise.resolve();
  if (friendsInitPromise) return friendsInitPromise;
  friendsInitPromise = (async () => {
    try {
      await ensureMyCode();
      const me = currentUser.uid;
      friendsUnsubs.push(db.collection('users').doc(me).collection('friends').onSnapshot(s => {
        friendsCache = s.docs.map(d => ({ id: d.id, ...d.data() }));
        friendsCache.forEach(f => {
          const cid = [me, f.uid].sort().join('_');
          if (!chatsByFriend[f.uid]) {
            chatsByFriend[f.uid] = {};
            friendsUnsubs.push(db.collection('chats').doc(cid).onSnapshot(cs => {
              if (cs.exists) { chatsByFriend[f.uid] = cs.data(); renderFriendsUI(); }
            }, () => {}));
          }
        });
        renderFriendsUI();
      }));
      friendsUnsubs.push(db.collection('friend_requests').where('to', '==', me).onSnapshot(s => {
        requestsCache = s.docs.map(d => ({ id: d.id, ...d.data() }));
        renderFriendsUI();
      }));
      friendsUnsubs.push(db.collection('calls').where('to_uid', '==', me).where('status', '==', 'ringing').onSnapshot(s => {
        s.docChanges().forEach(ch => {
          if (ch.type === 'added') {
            const call = { id: ch.doc.id, ...ch.doc.data() };
            if (Date.now() - (call.createdAt || 0) > 60000) { ch.doc.ref.delete().catch(() => {}); return; }
            showIncomingCall(call);
          } else if (ch.type === 'modified') {
            const call = { id: ch.doc.id, ...ch.doc.data() };
            if (call.status === 'rejected' || call.status === 'ended' || call.status === 'cancelled') hideIncomingCall();
          }
        });
      }, e => console.warn('calls listener', e)));
      friendsReady = true; renderFriendsUI();
    } catch (e) { friendsInitPromise = null; throw e; }
  })();
  friendsInitPromise.catch(() => {});
  return friendsInitPromise;
}

function teardownFriends() {
  friendsUnsubs.forEach(u => { try { u(); } catch (e) {} });
  friendsUnsubs = []; friendsReady = false; friendsInitPromise = null; myFriendCode = null;
  if (outgoingCallUnsub) { try { outgoingCallUnsub(); } catch (e) {} outgoingCallUnsub = null; }
  if (chatUnsub) { try { chatUnsub(); } catch (e) {} chatUnsub = null; }
  chatsByFriend = {}; chatOpenWith = null; chatMsgsCache = [];
  $('chatOverlay').style.display = 'none';
  friendsCache = []; requestsCache = []; renderFriendsUI();
  hideIncomingCall();
}

function playRingtone() {
  if (ringtoneAudio) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const ringOnce = () => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine';
      o.frequency.setValueAtTime(440, ctx.currentTime);
      o.frequency.setValueAtTime(480, ctx.currentTime + 0.45);
      g.gain.setValueAtTime(0.28, ctx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.95);
      o.connect(g); g.connect(ctx.destination);
      o.start(); o.stop(ctx.currentTime + 0.95);
    };
    ringOnce();
    ringtoneAudio = { ctx };
    window._ringInterval = setInterval(() => { try { ringOnce(); } catch (e) {} }, 2000);
  } catch (e) {}
}
function stopRingtone() {
  if (window._ringInterval) { clearInterval(window._ringInterval); window._ringInterval = null; }
  if (ringtoneAudio) { try { ringtoneAudio.ctx.close(); } catch (e) {} ringtoneAudio = null; }
}

function showIncomingCall(call) {
  if (currentIncomingCall) return;
  currentIncomingCall = call;
  $('callIcon').textContent = call.call_type === 'video' ? '📹' : '📞';
  $('callName').textContent = call.from_name || 'Unknown';
  $('callStatus').textContent = call.call_type === 'video' ? frT('incomingVideo') : frT('incomingVoice');
  callOverlay.classList.add('active');
  playRingtone();
}
function hideIncomingCall() {
  currentIncomingCall = null;
  callOverlay.classList.remove('active');
  stopRingtone();
}

async function acceptCall() {
  if (!currentIncomingCall || !db) return;
  const call = currentIncomingCall;
  hideIncomingCall();
  try {
    await db.collection('calls').doc(call.id).update({ status: 'accepted', acceptedAt: Date.now() });
    $('remoteJoinOverlay').style.display = 'none';
    $('chatOverlay').style.display = 'none';
    const isVideo = call.call_type === 'video';
    await connectRemote(call.room_code, myDisplayName(), myLang, false, isVideo, call.from_name || 'Friend');
  } catch (e) { console.warn('accept call error', e); }
}

async function declineCall() {
  if (!currentIncomingCall || !db) return;
  const call = currentIncomingCall;
  hideIncomingCall();
  try { await db.collection('calls').doc(call.id).update({ status: 'rejected', rejectedAt: Date.now() }); } catch (e) {}
}

async function callFriend(friend, withVideo = false) {
  if (!db || !currentUser || !friend) return;
  try {
    setFrMsg(frT('ringing') + (friend.name || '') + '...');
    const res = await fetch(ROOM_CREATE_URL, { method: 'POST' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    const roomCode = data.code;

    const callRef = await db.collection('calls').add({
      from_uid: currentUser.uid,
      from_name: myDisplayName(),
      to_uid: friend.uid,
      room_code: roomCode,
      call_type: withVideo ? 'video' : 'voice',
      status: 'ringing',
      createdAt: Date.now()
    });
    outgoingCallDocId = callRef.id;

    if (outgoingCallUnsub) { try { outgoingCallUnsub(); } catch (e) {} }
    outgoingCallUnsub = callRef.onSnapshot(snap => {
      if (!snap.exists) return;
      const d = snap.data();
      if (d.status === 'rejected') {
        if (appMode === 'remote') cleanupAll();
        if (outgoingCallUnsub) { outgoingCallUnsub(); outgoingCallUnsub = null; }
      }
    });

    $('remoteJoinOverlay').style.display = 'none';
    $('chatOverlay').style.display = 'none';
    setFrMsg('');
    await connectRemote(roomCode, myDisplayName(), myLang, true, withVideo, friend.name || 'Friend');

    setTimeout(async () => {
      try {
        const s = await callRef.get();
        if (s.exists && s.data().status === 'ringing') {
          await callRef.update({ status: 'cancelled' });
        }
      } catch (e) {}
    }, 35000);
  } catch (e) {
    setFrMsg(frErrText(e));
  }
}
$('callAccept').addEventListener('click', acceptCall);
$('callDecline').addEventListener('click', declineCall);

async function sendFriendRequest(raw) {
  const code = (raw || '').trim().toUpperCase(); if (!code) return;
  if (code === myFriendCode) return setFrMsg(frT('self'));
  try {
    const c = await db.collection('codes').doc(code).get();
    if (!c.exists) return setFrMsg(frT('notfound'));
    const to = c.data().uid;
    if (friendsCache.some(f => f.uid === to)) return setFrMsg(frT('already'));
    const incoming = requestsCache.find(r => r.from === to);
    if (incoming) { await acceptRequest(incoming); return; }
    await db.collection('friend_requests').doc(currentUser.uid + '_' + to).set({
      from: currentUser.uid, fromName: myDisplayName(), to, createdAt: Date.now()
    });
    setFrMsg(frT('sent')); $('frAddInput').value = '';
  } catch (e) { setFrMsg(frErrText(e)); }
}
async function acceptRequest(r) {
  try {
    const me = currentUser.uid, other = r.from, now = Date.now();
    const batch = db.batch();
    batch.set(db.collection('users').doc(other).collection('friends').doc(me), { uid: me, name: myDisplayName(), since: now });
    batch.set(db.collection('users').doc(me).collection('friends').doc(other), { uid: other, name: r.fromName || '?', since: now });
    batch.delete(db.collection('friend_requests').doc(r.id));
    await batch.commit();
  } catch (e) { setFrMsg(frErrText(e)); }
}
async function declineRequest(r) { try { await db.collection('friend_requests').doc(r.id).delete(); } catch (e) { setFrMsg(frErrText(e)); } }
async function removeFriend(f) {
  if (!confirm(frT('confirmRemove'))) return;
  try {
    const me = currentUser.uid;
    const batch = db.batch();
    batch.delete(db.collection('users').doc(me).collection('friends').doc(f.uid));
    batch.delete(db.collection('users').doc(f.uid).collection('friends').doc(me));
    await batch.commit();
  } catch (e) { setFrMsg(frErrText(e)); }
}

$('frAddBtn').addEventListener('click', () => sendFriendRequest($('frAddInput').value));
$('frAddInput').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); sendFriendRequest($('frAddInput').value); } });
$('frCopyCode').addEventListener('click', () => {
  if (!myFriendCode) return;
  navigator.clipboard.writeText(myFriendCode).then(() => setFrMsg(frT('copied'))).catch(() => alert(myFriendCode));
});

// ===== TTS & WebSocket =====
async function speak(text, lang) {
  if (!text) return;
  stopAudio();
  const cleaned = cleanTextForTTS(text);
  if (!cleaned) return;
  const myId = ++currentSpeechId;
  isBotTalking = true; setAvatarState(true);

  let retryCount = 0;
  while (retryCount <= 2) {
    try {
      const voice = voiceSelect ? voiceSelect.value : 'woman';
      const res = await fetch(TTS_URL, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: cleaned.slice(0, 4000), lang: lang || 'ar', voice, session_id: SESSION_ID })
      });
      if (!res.ok) throw new Error('tts ' + res.status);
      if (myId !== currentSpeechId) return;
      const blob = await res.blob(); const url = URL.createObjectURL(blob);
      currentAudio = new Audio(url);
      currentAudio.onended = () => { URL.revokeObjectURL(url); isBotTalking = false; setAvatarState(false); document.querySelectorAll('.msg.playing').forEach(m => m.classList.remove('playing')); };
      currentAudio.onerror = () => { URL.revokeObjectURL(url); isBotTalking = false; setAvatarState(false); document.querySelectorAll('.msg.playing').forEach(m => m.classList.remove('playing')); };
      await currentAudio.play().catch(() => {});
      return;
    } catch (e) {
      retryCount++;
      if (retryCount > 2) break;
      await new Promise(r => setTimeout(r, 500));
    }
  }
  if (myId !== currentSpeechId) return;
  if ('speechSynthesis' in window) {
    try {
      const utt = new SpeechSynthesisUtterance(cleaned);
      utt.lang = localeFor(lang || 'ar');
      utt.onend = () => { isBotTalking = false; setAvatarState(false); };
      utt.onerror = () => { isBotTalking = false; setAvatarState(false); };
      speechSynthesis.speak(utt);
    } catch (e) { isBotTalking = false; setAvatarState(false); }
  } else { isBotTalking = false; setAvatarState(false); }
}
function stopAudio() {
  currentSpeechId++;
  if (currentAudio) { try { currentAudio.pause(); currentAudio.currentTime = 0; } catch (e) {} currentAudio = null; }
  if ('speechSynthesis' in window) { try { speechSynthesis.cancel(); } catch (e) {} }
  isBotTalking = false; setAvatarState(false);
  document.querySelectorAll('.msg.playing').forEach(m => m.classList.remove('playing'));
}
function setAvatarState(talking) {
  try {
    if (avatarVideo && avatarVideo.style.display === 'block' && avatarVideo.src) {
      if (talking) avatarVideo.play().catch(() => {});
      else { avatarVideo.pause(); try { avatarVideo.currentTime = 0; } catch (e) {} }
    }
  } catch (e) {}
}

function startPing() {
  stopPing();
  pingInterval = setInterval(() => {
    if (ws && ws.readyState === WebSocket.OPEN) { try { ws.send(JSON.stringify({ type: 'ping' })); } catch (e) {} }
  }, 20000);
}
function stopPing() { if (pingInterval) { clearInterval(pingInterval); pingInterval = null; } }
function connectWS(roomCode) {
  try { if (ws) ws.close(); } catch (e) {}
  ws = new WebSocket(WS_BASE + '/ws/' + String(roomCode).toUpperCase());
  ws.onopen = () => { try { ws.send(JSON.stringify({ type: 'join', name: myName, lang: myLang })); } catch (e) {} startPing(); };
  ws.onmessage = (evt) => { try { handleWSMessage(JSON.parse(evt.data)); } catch (e) {} };
  ws.onerror = () => {};
  ws.onclose = () => {
    stopPing();
    if (shouldReconnect && hasJoinedOnce && currentRoomCode) {
      if (wsReconnectTimer) clearTimeout(wsReconnectTimer);
      wsReconnectTimer = setTimeout(() => { if (shouldReconnect && currentRoomCode) connectWS(currentRoomCode); }, 3000);
    }
  };
}
function sendRemoteMessage(text) {
  if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
  try { ws.send(JSON.stringify({ type: 'message', text, translate: !!isTranslatorMode })); } catch (e) {}
}

async function handleWSMessage(msg) {
  if (!msg || !msg.type) return;
  const type = msg.type;
  if (type === 'pong') return;
  if (type === 'error') { addMsg('⚠️ ' + (msg.message || ''), 'bot'); return; }
  if (type === 'joined') {
    hasJoinedOnce = true;
    const n = (msg.users || []).length;
    if (onlineCount) onlineCount.textContent = n + '/2';
    resetStatus();
    if (appMode === 'remote' && myIsCaller && !_rtcInitiated && n > 1) {
      _rtcInitiated = true; setTimeout(() => startVideoCall(true, callWithVideo), 300);
    }
    return;
  }
  if (type === 'user_joined') {
    if (onlineCount) onlineCount.textContent = '2/2';
    if (appMode === 'remote' && myIsCaller && !_rtcInitiated) {
      _rtcInitiated = true; setTimeout(() => startVideoCall(true, callWithVideo), 300);
    }
    return;
  }
  if (type === 'user_left') {
    if (onlineCount) onlineCount.textContent = '1/2';
    return;
  }
  if (type === 'translated') {
    if (msg.is_mine) return;
    addMsg(msg.original || '', 'user-b', msg.from_lang || 'en');
    if (isTranslatorMode && msg.translated && msg.translated !== msg.original) {
      addMsg('↳ ' + msg.translated, 'bot', msg.target_lang || myLang);
      if (!msg.no_tts) speak(msg.translated, msg.target_lang || myLang);
    }
    return;
  }
  if (type === 'chat_media') {
    addMsg('', 'user-b', msg.from_lang || 'en', msg.data);
    return;
  }
  if (type === 'rtc-offer') { await handleRtcOffer(msg.offer); return; }
  if (type === 'rtc-answer') { await handleRtcAnswer(msg.answer); return; }
  if (type === 'rtc-ice') { await handleRtcIce(msg.candidate); return; }
}
async function handleRtcOffer(offer) {
  try {
    if (!pc) await startVideoCall(false, callWithVideo);
    await pc.setRemoteDescription(offer);
    const answer = await pc.createAnswer();
    await pc.setLocalDescription(answer);
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'rtc-answer', answer }));
    for (const c of iceCandidatesQueue) { try { await pc.addIceCandidate(c); } catch (e) {} }
    iceCandidatesQueue = [];
  } catch (e) {}
}
async function handleRtcAnswer(answer) {
  try {
    if (!pc || pc.signalingState !== 'have-local-offer') return;
    await pc.setRemoteDescription(answer);
    for (const c of iceCandidatesQueue) { try { await pc.addIceCandidate(c); } catch (e) {} }
    iceCandidatesQueue = [];
  } catch (e) {}
}
async function handleRtcIce(candidate) {
  if (!candidate) return;
  if (!pc || !pc.remoteDescription) { iceCandidatesQueue.push(candidate); return; }
  try { await pc.addIceCandidate(candidate); } catch (e) {}
}

async function connectRemote(roomCode, participantName, lang, isCaller, withVideo = true, peerName = 'Call') {
  myName = participantName; myLang = lang;
  currentRoomCode = String(roomCode).toUpperCase();
  myIsCaller = !!isCaller; hasJoinedOnce = false; shouldReconnect = true;
  _rtcInitiated = false; iceCandidatesQueue = [];
  callWithVideo = !!withVideo;
  isTranslatorMode = chTranslateEnabled;
  roomCodeLabel.textContent = peerName;
  setModeUI('remote');
  setStatus('...');
  connectWS(currentRoomCode);
}

// ===== 1-to-1 Messenger Chat =====
function updateChTransUI() {
  const btn = $('chTransToggle');
  if (!btn) return;
  btn.textContent = chTranslateEnabled ? '🌐 ON' : '🌐 OFF';
  btn.classList.toggle('active', chTranslateEnabled);
  $('chLang').style.display = chTranslateEnabled ? 'inline-block' : 'none';
  $('chSubStatus').textContent = chTranslateEnabled ? uiT('chatTransActive') : uiT('chatSameLang');
}
$('chTransToggle').addEventListener('click', () => {
  chTranslateEnabled = !chTranslateEnabled;
  updateChTransUI();
});

async function openChat(friend) {
  if (!db || !currentUser || !friend) return;
  chatOpenWith = friend; chatMsgsCache = [];
  $('chName').textContent = friend.name || '?';
  $('chLang').value = myLang || 'ar';
  updateChTransUI();
  $('chMsgs').innerHTML = ''; $('chStatus').textContent = '...';
  $('chatOverlay').style.display = 'flex';
  const chatId = [currentUser.uid, friend.uid].sort().join('_');
  if (chatUnsub) { try { chatUnsub(); } catch (e) {} }
  chatUnsub = db.collection('chats').doc(chatId).collection('messages').orderBy('createdAt', 'asc').limit(100)
    .onSnapshot(snap => {
      chatMsgsCache = snap.docs.map(d => ({ id: d.id, ...d.data() }));
      renderChatMsgs(); $('chStatus').textContent = '';
      try { db.collection('chats').doc(chatId).set({ ['unread_' + currentUser.uid]: 0 }, { merge: true }); } catch (e) {}
    }, err => { $('chStatus').textContent = '⚠️ ' + (err.message || ''); });
}

function renderChatMsgs() {
  const box = $('chMsgs'); box.innerHTML = '';
  chatMsgsCache.forEach(m => {
    const mine = m.from === currentUser.uid;
    const div = document.createElement('div');
    div.className = 'ch-bubble ' + (mine ? 'mine' : 'theirs');
    div.setAttribute('dir', 'auto');
    let html = escapeHtml(m.text || '');
    if (m.translated && m.translated !== m.text) {
      html += '<br><span style="font-size:12px; opacity:0.85; font-style:italic; margin-top:4px; display:block; color:#a7f3d0;">↳ ' + escapeHtml(m.translated) + '</span>';
    }
    div.innerHTML = html;
    div.addEventListener('click', () => {
      const toSpeak = (m.translated && m.translated !== m.text) ? m.translated : m.text;
      const spLang = (m.translated && m.translated !== m.text) ? (m.targetLang || myLang) : (m.fromLang || myLang);
      speak(toSpeak, spLang);
    });
    box.appendChild(div);
  });
  box.scrollTop = box.scrollHeight;
}

async function sendChatMessage(overrideText = null) {
  const text = (overrideText !== null ? overrideText : ($('chInput').value || '')).trim();
  if (!text || !chatOpenWith || !db || !currentUser) return;
  const targetLang = $('chLang').value || 'en';
  if (overrideText === null) $('chInput').value = '';
  let translated = '';

  if (chTranslateEnabled && targetLang !== myLang) {
    $('chStatus').textContent = '...';
    try {
      const res = await fetch(SERVER_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: [
            { role: 'system', content: 'Translate from ' + langNameFor(myLang) + ' to ' + langNameFor(targetLang) + '. Output ONLY the translation.' },
            { role: 'user', content: text }
          ],
          is_translation: true
        })
      });
      const data = await res.json();
      translated = (data.reply || '').trim();
    } catch (e) { translated = ''; }
  }

  try {
    const chatId = [currentUser.uid, chatOpenWith.uid].sort().join('_');
    const now = Date.now();
    await db.collection('chats').doc(chatId).collection('messages').add({
      from: currentUser.uid, fromName: myDisplayName(), text, translated,
      fromLang: myLang, targetLang, createdAt: now
    });
    await db.collection('chats').doc(chatId).set({
      lastMessage: text, lastAt: now,
      ['unread_' + chatOpenWith.uid]: firebase.firestore.FieldValue.increment(1)
    }, { merge: true });
    $('chStatus').textContent = '';
  } catch (e) { $('chStatus').textContent = '⚠️ ' + (e.message || ''); }
}

$('chMicBtn').addEventListener('click', async () => {
  if (chRecorder && chRecorder.state === 'recording') {
    chRecorder.stop();
    $('chMicBtn').classList.remove('recording');
    return;
  }
  try {
    chStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : 'audio/webm';
    chRecorder = new MediaRecorder(chStream, { mimeType });
    chChunks = [];
    const startTs = Date.now();
    chRecorder.ondataavailable = e => { if (e.data.size > 0) chChunks.push(e.data); };
    chRecorder.onstop = async () => {
      if (chStream) chStream.getTracks().forEach(t => t.stop());
      const dur = Date.now() - startTs;
      if (dur < 700 || !chChunks.length) return;
      $('chStatus').textContent = '...';
      const fd = new FormData();
      fd.append('file', new Blob(chChunks, { type: mimeType }), 'audio.webm');
      fd.append('language', myLang);
      fd.append('target_lang', myLang);
      fd.append('duration_ms', String(dur));
      try {
        const res = await fetch(TRANSCRIBE_URL, { method: 'POST', body: fd });
        if (res.ok) {
          const data = await res.json();
          if (data.original && data.original.length > 1) {
            await sendChatMessage(data.original);
            return;
          }
        }
      } catch (e) {}
      $('chStatus').textContent = '';
    };
    chRecorder.start(500);
    $('chMicBtn').classList.add('recording');
    $('chStatus').textContent = '🎤 ...';
  } catch (e) {
    $('chStatus').textContent = '⚠️';
  }
});

$('chVoiceCallBtn').addEventListener('click', () => { if (chatOpenWith) callFriend(chatOpenWith, false); });
$('chVideoCallBtn').addEventListener('click', () => { if (chatOpenWith) callFriend(chatOpenWith, true); });

if ($('chBack')) $('chBack').addEventListener('click', () => {
  $('chatOverlay').style.display = 'none';
  if (chatUnsub) { try { chatUnsub(); } catch (e) {} chatUnsub = null; }
  chatOpenWith = null;
});
if ($('chSend')) $('chSend').addEventListener('click', () => sendChatMessage());
if ($('chInput')) $('chInput').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChatMessage(); }
});

changeAuthLang(localStorage.getItem('authLang') || 'ar');
</script>
</body>
</html>
