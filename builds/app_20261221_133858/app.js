const TIMES = {
    focus: 25 * 60,
    shortBreak: 5 * 60,
    longBreak: 15 * 60
};

const LABELS = {
    focus: "وقت العمل",
    shortBreak: "استراحة قصيرة",
    longBreak: "استراحة طويلة"
};

const COLORS = {
    focus: "#FF6B6B",
    shortBreak: "#4ECDC4",
    longBreak: "#4ECDC4"
};

let currentMode = 'focus';
let timeLeft = TIMES[currentMode];
let timerId = null;
let isRunning = false;
let soundEnabled = true;
let wakeLock = null;

// عناصر الواجهة
const startBtn = document.getElementById('start-btn');
const resetBtn = document.getElementById('reset-btn');
const timerDisplay = document.getElementById('timer-display');
const timerStatus = document.getElementById('timer-status');
const modeButtons = document.querySelectorAll('.mode-btn');
const soundToggle = document.getElementById('sound-toggle');
const soundIcon = document.getElementById('sound-icon');
const circle = document.querySelector('.progress-ring__circle');

const radius = circle.r.baseVal.value;
const circumference = radius * 2 * Math.PI;
circle.style.strokeDasharray = `${circumference} ${circumference}`;

function setProgress(percent) {
    const offset = circumference - (percent / 100) * circumference;
    circle.style.strokeDashoffset = offset;
}

function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

function updateDisplay() {
    timerDisplay.textContent = formatTime(timeLeft);
    const totalTime = TIMES[currentMode];
    const progressPercent = ((totalTime - timeLeft) / totalTime) * 100;
    setProgress(progressPercent);
    
    let titleTime = formatTime(timeLeft);
    document.title = `${titleTime} - ${LABELS[currentMode]}`;
}

// إدارة Wake Lock لمنع انطفاء الشاشة
async function requestWakeLock() {
    if ('wakeLock' in navigator) {
        try {
            wakeLock = await navigator.wakeLock.request('screen');
        } catch (err) {
            console.error(`${err.name}, ${err.message}`);
        }
    }
}

function releaseWakeLock() {
    if (wakeLock !== null) {
        wakeLock.release().then(() => {
            wakeLock = null;
        });
    }
}

// إصدار تنبيه صوتي بسيط باستخدام Web Audio API
function playAlarmSound() {
    if (!soundEnabled) return;
    try {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const oscillator = audioCtx.createOscillator();
        const gainNode = audioCtx.createGain();
        
        oscillator.type = 'sine';
        oscillator.frequency.setValueAtTime(587.33, audioCtx.currentTime);
        
        gainNode.gain.setValueAtTime(0.1, audioCtx.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 1.5);
        
        oscillator.connect(gainNode);
        gainNode.connect(audioCtx.destination);
        
        oscillator.start();
        oscillator.stop(audioCtx.currentTime + 1.5);
    } catch (e) {
        console.log('Audio not supported or blocked');
    }
}

function switchMode(mode) {
    if (isRunning) {
        pauseTimer();
    }
    currentMode = mode;
    timeLeft = TIMES[mode];
    
    modeButtons.forEach(btn => {
        if (btn.dataset.mode === mode) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    
    timerStatus.textContent = LABELS[mode];
    const accentColor = COLORS[mode];
    document.documentElement.style.setProperty('--current-accent', accentColor);
    startBtn.style.backgroundColor = accentColor;
    
    updateDisplay();
}

function startTimer() {
    if (isRunning) return;
    isRunning = true;
    startBtn.textContent = 'إيقاف مؤقت';
    requestWakeLock();
    
    timerId = setInterval(() => {
        if (timeLeft > 0) {
            timeLeft--;
            updateDisplay();
        } else {
            clearInterval(timerId);
            isRunning = false;
            startBtn.textContent = 'تشغيل';
            releaseWakeLock();
            playAlarmSound();
            
            if ('vibrate' in navigator) {
                navigator.vibrate([200, 100, 200]);
            }
            
            if (currentMode === 'focus') {
                switchMode('shortBreak');
            } else {
                switchMode('focus');
            }
        }
    }, 1000);
}

function pauseTimer() {
    clearInterval(timerId);
    isRunning = false;
    startBtn.textContent = 'تشغيل';
    releaseWakeLock();
}

function resetTimer() {
    pauseTimer();
    timeLeft = TIMES[currentMode];
    updateDisplay();
}

startBtn.addEventListener('click', () => {
    if (isRunning) {
        pauseTimer();
    } else {
        startTimer();
    }
});

resetBtn.addEventListener('click', resetTimer);

modeButtons.forEach(btn => {
    btn.addEventListener('click', (e) => {
        const mode = e.currentTarget.dataset.mode;
        if (mode) {
            switchMode(mode);
        }
    });
});

soundToggle.addEventListener('click', () => {
    soundEnabled = !soundEnabled;
    if (soundEnabled) {
        soundIcon.innerHTML = '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>';
    } else {
        soundIcon.innerHTML = '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><line x1="23" y1="9" x2="17" y2="15"></line><line x1="17" y1="9" x2="23" y2="15"></line>';
    }
});

updateDisplay();