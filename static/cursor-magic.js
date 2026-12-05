/**
 * cursor-magic.js
 * Requires GSAP and THREE to be loaded before this script.
 */
(function () {
  'use strict';

  /* ─────────────────────────────────────────────────────
     1.  CSS injected at runtime
  ───────────────────────────────────────────────────── */
  const style = document.createElement('style');
  style.textContent = `
    *, *::before, *::after { cursor: none !important; }

    #mc-star {
      position: fixed; top: 0; left: 0; z-index: 99999;
      width: 30px; height: 30px;
      pointer-events: none;
      transform-origin: 15px 15px;
      filter: drop-shadow(0 0 6px #FFD700) drop-shadow(0 0 12px #FF8C00);
      will-change: transform;
    }

    #mc-ring {
      position: fixed; top: 0; left: 0; z-index: 99997;
      width: 52px; height: 52px; border-radius: 50%;
      background: radial-gradient(circle, rgba(255,210,0,.22) 0%, transparent 70%);
      pointer-events: none;
      will-change: transform;
    }

    #mc-dot {
      position: fixed; top: 0; left: 0; z-index: 99998;
      width: 8px; height: 8px; border-radius: 50%;
      background: #fff;
      box-shadow: 0 0 6px 2px rgba(255,255,255,.9);
      pointer-events: none;
      will-change: transform;
    }

    .mc-p {
      position: fixed; pointer-events: none; z-index: 99996;
      border-radius: 50%;
      will-change: transform, opacity;
    }

  `;
  document.head.appendChild(style);

  /* ─────────────────────────────────────────────────────
     2.  DOM elements
  ───────────────────────────────────────────────────── */
  const star = document.createElement('div');
  star.id = 'mc-star';
  star.innerHTML = `<svg viewBox="0 0 30 30" xmlns="http://www.w3.org/2000/svg">
    <polygon points="15,1 18.5,11 29,11 20.5,17.5 23.5,28 15,21.5 6.5,28 9.5,17.5 1,11 11.5,11"
      fill="#FFD700" stroke="#FF8C00" stroke-width="1.2" stroke-linejoin="round"/>
  </svg>`;

  const ring = document.createElement('div'); ring.id = 'mc-ring';
  const dot  = document.createElement('div'); dot.id  = 'mc-dot';

  document.body.appendChild(ring);
  document.body.appendChild(dot);
  document.body.appendChild(star);

  /* ─────────────────────────────────────────────────────
     3.  State
  ───────────────────────────────────────────────────── */
  const COLORS = ['#FF6B6B','#FF9F43','#FFD93D','#6BCB77','#4D96FF','#CC8BFF','#FF6FC8','#00D2FF'];
  let mx = window.innerWidth / 2, my = window.innerHeight / 2;
  let cx = mx, cy = my;                 // cursor smooth position
  let rx = mx, ry = my;                 // ring (slower)
  let angle  = 0, spinVel = 0;          // star rotation
  let lastMx = mx, lastMy = my;
  let hovering = false;

  /* ─────────────────────────────────────────────────────
     4.  Mouse tracking
  ───────────────────────────────────────────────────── */
  document.addEventListener('mousemove', e => {
    const dx = e.clientX - lastMx;
    const dy = e.clientY - lastMy;
    const spd = Math.sqrt(dx * dx + dy * dy);
    mx = e.clientX; my = e.clientY;
    lastMx = mx; lastMy = my;

    if (spd > 4) {
      const n = Math.min(4, Math.floor(spd / 7) + 1);
      for (let i = 0; i < n; i++) spawnTrail(e.clientX, e.clientY, spd);
    }
  });

  /* ─────────────────────────────────────────────────────
     5.  GSAP ticker – smooth follow + spin
  ───────────────────────────────────────────────────── */
  gsap.ticker.add(() => {
    const lerpStar = 0.15, lerpRing = 0.08;
    cx += (mx - cx) * lerpStar;
    cy += (my - cy) * lerpStar;
    rx += (mx - rx) * lerpRing;
    ry += (my - ry) * lerpRing;

    // Spin proportional to movement speed
    const spd = Math.hypot(mx - cx, my - cy);
    spinVel += spd * 0.35;
    spinVel *= 0.86;
    angle   += spinVel * 0.25;

    gsap.set(star, { x: cx - 15, y: cy - 15, rotation: angle });
    gsap.set(ring, { x: rx - 26, y: ry - 26 });
    gsap.set(dot,  { x: cx - 4,  y: cy - 4  });
  });

  /* ─────────────────────────────────────────────────────
     6.  Particle trail
  ───────────────────────────────────────────────────── */
  function spawnTrail(x, y, spd) {
    const p = document.createElement('div');
    p.className = 'mc-p';
    const sz   = 4 + Math.random() * 6;
    const col  = COLORS[Math.floor(Math.random() * COLORS.length)];
    p.style.cssText =
      `width:${sz}px;height:${sz}px;background:${col};` +
      `left:${x - sz/2}px;top:${y - sz/2}px;` +
      `box-shadow:0 0 ${sz + 2}px ${col};`;
    document.body.appendChild(p);

    gsap.to(p, {
      x:       (Math.random() - .5) * 48,
      y:       -15 - Math.random() * 35,
      scale:   0,
      opacity: 0,
      duration:0.55 + Math.random() * 0.35,
      ease:    'power2.out',
      onComplete: () => p.remove()
    });
  }

  /* ─────────────────────────────────────────────────────
     7.  Click burst
  ───────────────────────────────────────────────────── */
  document.addEventListener('click', e => {
    gsap.timeline()
      .to(star, { scale: 2.0, duration: 0.12, ease: 'power2.out' })
      .to(star, { scale: hovering ? 1.6 : 1, duration: 0.55, ease: 'elastic.out(1,.4)' });

    for (let i = 0; i < 16; i++) {
      const p = document.createElement('div');
      p.className = 'mc-p';
      const col = COLORS[i % COLORS.length];
      const sz  = 6 + Math.random() * 8;
      p.style.cssText =
        `width:${sz}px;height:${sz}px;background:${col};` +
        `left:${e.clientX - sz/2}px;top:${e.clientY - sz/2}px;` +
        `box-shadow:0 0 ${sz * 1.8}px ${col};`;
      document.body.appendChild(p);
      const a = (i / 16) * Math.PI * 2;
      const r = 45 + Math.random() * 55;
      gsap.to(p, {
        x: Math.cos(a) * r, y: Math.sin(a) * r,
        scale: 0, opacity: 0,
        duration: 0.55 + Math.random() * 0.3,
        ease: 'power3.out',
        onComplete: () => p.remove()
      });
    }
  });

  /* ─────────────────────────────────────────────────────
     8.  Hover expansion on interactive elements
  ───────────────────────────────────────────────────── */
  function bindHover(el) {
    if (el.dataset.mcBound) return;
    el.dataset.mcBound = '1';
    el.addEventListener('mouseenter', () => {
      hovering = true;
      gsap.to(star, { scale: 1.7, duration: 0.3, ease: 'back.out(2)' });
      gsap.to(ring, { scale: 1.5, opacity: 0.9, duration: 0.3 });
    });
    el.addEventListener('mouseleave', () => {
      hovering = false;
      gsap.to(star, { scale: 1,   duration: 0.3, ease: 'back.out(2)' });
      gsap.to(ring, { scale: 1,   opacity: 1,   duration: 0.3 });
    });
  }

  const HOVER_SEL = 'button,a,input[type="range"],.char-card,.video-card,.scenario-choice-btn,.preview-card';

  function bindAll() {
    document.querySelectorAll(HOVER_SEL).forEach(bindHover);
  }
  bindAll();

  // Rebind when new elements are added dynamically (scenario answers, etc.)
  const mo = new MutationObserver(bindAll);
  mo.observe(document.body, { childList: true, subtree: true });

})();;
