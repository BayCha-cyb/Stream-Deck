let previousAppsString = "";
let previousActiveString = "";
let appReady = false;

// ─────────────────────────────────────────────
// SPLASH SCREEN LOGIC
// ─────────────────────────────────────────────
function runSplash() {
    const splash      = document.getElementById('splash');
    const appWrapper  = document.getElementById('appWrapper');
    const loaderBar   = document.getElementById('loaderBar');
    const loaderText  = document.getElementById('loaderText');
    const splashLogo  = document.getElementById('splashLogo');
    const splashTitle = document.getElementById('splashTitle');
    const splashSub   = document.getElementById('splashSub');
    const splashLoader= document.getElementById('splashLoader');

    const messages = [
        "Connecting to PC...",
        "Reading open windows...",
        "Extracting icons...",
        "Almost ready..."
    ];

    // Animate the logo in
    setTimeout(() => splashLogo.classList.add('visible'), 100);
    setTimeout(() => splashTitle.classList.add('visible'), 400);
    setTimeout(() => splashSub.classList.add('visible'), 650);
    setTimeout(() => splashLoader.classList.add('visible'), 900);

    // Loading bar fills over ~2.5 seconds, cycling through messages
    let progress = 0;
    let msgIndex = 0;

    const fillInterval = setInterval(() => {
        progress += 1.8;
        loaderBar.style.width = Math.min(progress, 95) + '%';

        // Cycle message every 25%
        const newMsgIndex = Math.min(Math.floor(progress / 25), messages.length - 1);
        if (newMsgIndex !== msgIndex) {
            msgIndex = newMsgIndex;
            loaderText.style.opacity = '0';
            setTimeout(() => {
                loaderText.textContent = messages[msgIndex];
                loaderText.style.opacity = '1';
            }, 200);
        }

        if (progress >= 95) clearInterval(fillInterval);
    }, 50);

    // After 2.8s, check if the API is reachable, then finish
    setTimeout(() => {
        fetch('/api/running')
            .then(() => finishSplash(loaderBar, loaderText, splash, appWrapper))
            .catch(() => finishSplash(loaderBar, loaderText, splash, appWrapper));
    }, 2800);
}

function finishSplash(loaderBar, loaderText, splash, appWrapper) {
    // Snap bar to 100%
    loaderBar.style.width = '100%';
    loaderText.textContent = "Ready!";

    setTimeout(() => {
        // Fade out splash
        splash.classList.add('splash-out');

        // Fade in app
        appWrapper.classList.add('app-visible');

        // Start polling after splash
        setTimeout(() => {
            appReady = true;
            loadRunningApps();
            setInterval(loadRunningApps, 500);
            setInterval(checkActiveWindow, 500);
        }, 400);

    }, 400);
}


// ─────────────────────────────────────────────
// 1. THE GRID
// ─────────────────────────────────────────────
function loadRunningApps() {
    if (!appReady) return;

    fetch('/api/running')
        .then(response => response.json())
        .then(data => {
            const currentAppsString = JSON.stringify(data.apps);
            if (currentAppsString === previousAppsString) return;
            previousAppsString = currentAppsString;

            const grid = document.getElementById('grid');

            // Fade out existing buttons, then rebuild
            grid.classList.add('grid-updating');

            setTimeout(() => {
                grid.innerHTML = '';

                data.apps.forEach((app, index) => {
                    const btn = document.createElement('button');
                    btn.className = 'app-btn dynamic-btn';

                    // Staggered pop-in animation per button
                    btn.style.animationDelay = `${index * 40}ms`;
                    btn.classList.add('btn-popin');

                    const cleanName = app.process.replace('.exe', '');
                    const displayName = cleanName.charAt(0).toUpperCase() + cleanName.slice(1);

                    btn.innerHTML = `
                        <img src="/api/icon/${app.process}"
                            class="real-icon" alt="${cleanName}">
                        <span class="app-label">${displayName}</span>
                    `;

                    btn.onclick = () => {
                        // Ripple effect on tap
                        btn.classList.add('tapped');
                        setTimeout(() => btn.classList.remove('tapped'), 300);

                        fetch('/api/focus', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ hwnd: app.hwnd })
                        });
                    };

                    grid.appendChild(btn);
                });

                grid.classList.remove('grid-updating');
            }, 150);
        })
        .catch(err => console.error("Grid fetch failed:", err));
}


// ─────────────────────────────────────────────
// 2. THE BANNER
// ─────────────────────────────────────────────
function checkActiveWindow() {
    if (!appReady) return;

    fetch('/api/active')
        .then(response => response.json())
        .then(data => {
            if (data.skip) return;

            const currentActiveString = JSON.stringify(data);
            if (currentActiveString === previousActiveString) return;
            previousActiveString = currentActiveString;

            const banner = document.getElementById('activeBanner');
            banner.classList.add('banner-updating');

            setTimeout(() => {
                const iconHtml = `<img src="/api/icon/${data.process}"
                    style="width:38px;height:38px;object-fit:contain;border-radius:8px;">`;
                document.getElementById('activeIcon').innerHTML = iconHtml;

                const formattedName = data.name.charAt(0).toUpperCase() + data.name.slice(1);
                document.getElementById('activeName').innerText = formattedName;

                let subtitle = data.title;
                if (subtitle.length > 35) subtitle = subtitle.substring(0, 35) + "...";
                document.getElementById('activeWindowText').innerText = subtitle;

                banner.classList.remove('banner-updating');
            }, 150);
        })
        .catch(() => console.error("Could not reach PC"));
}


// ─────────────────────────────────────────────
// BOOT
// ─────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', runSplash);
