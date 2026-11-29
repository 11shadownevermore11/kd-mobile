/* Local map for WebViews that cannot start a WebGL renderer. */
function startOverview(container, bridge) {
  container.textContent = '';
  container.classList.add('overview');
  const canvas = document.createElement('canvas');
  const markers = document.createElement('div');
  markers.className = 'overview-markers';
  const controls = document.createElement('div');
  controls.className = 'overview-controls';
  const credit = document.createElement('a');
  credit.className = 'overview-credit';
  credit.href = 'https://www.openstreetmap.org/copyright';
  credit.textContent = '© OpenStreetMap';
  container.append(canvas, markers, controls, credit);

  const ctx = canvas.getContext('2d');
  const image = new Image();
  const points = new Map();
  const labels = [
    ['Донецк', 37.804, 48.008], ['Макеевка', 37.967, 48.047],
    ['Горловка', 38.061, 48.310], ['Мариуполь', 37.540, 47.099],
    ['Новоазовск', 38.080, 47.112], ['Седово', 38.155, 47.074],
  ];
  let atlas, data, center, scale, cameraKey;
  let heldShape = null;

  function project(lng, lat) {
    const tiles = 2 ** atlas.zoom;
    const rad = Math.max(-85, Math.min(85, lat)) * Math.PI / 180;
    return [((lng + 180) / 360 * tiles - atlas.x) * atlas.tileSize,
      ((1 - Math.asinh(Math.tan(rad)) / Math.PI) / 2 * tiles - atlas.y) * atlas.tileSize];
  }

  function valid(lat, lng) {
    return Number.isFinite(lat) && Number.isFinite(lng) && (lat !== 0 || lng !== 0);
  }

  function keepInside() {
    center = [Math.max(0, Math.min(image.width, center[0])), Math.max(0, Math.min(image.height, center[1]))];
  }

  function pixel(point) {
    return [(point[0] - center[0]) * scale + container.clientWidth / 2,
      (point[1] - center[1]) * scale + container.clientHeight / 2];
  }

  function inverse(x, y) {
    return [center[0] + (x - container.clientWidth / 2) / scale,
      center[1] + (y - container.clientHeight / 2) / scale];
  }

  function pathFor(coords) {
    ctx.beginPath();
    coords.forEach(([lat, lng], i) => {
      const [x, y] = pixel(project(lng, lat));
      if (!i) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
  }

  function draw() {
    if (!atlas || !center || !image.complete) return;
    const w = container.clientWidth, h = container.clientHeight;
    if (!w || !h) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
      canvas.width = Math.round(w * ratio);
      canvas.height = Math.round(h * ratio);
    }
    const night = !!(data && data.dark);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.fillStyle = night ? '#16243a' : '#e8efea';
    ctx.fillRect(0, 0, w, h);
    const [left, top] = pixel([0, 0]);
    if (night) ctx.filter = 'brightness(0.53) saturate(0.83)';
    ctx.drawImage(image, left, top, image.width * scale, image.height * scale);
    ctx.filter = 'none';
    ctx.font = '600 12px sans-serif';
    ctx.lineWidth = 3;
    ctx.strokeStyle = night ? '#172438' : '#fff';
    ctx.fillStyle = night ? '#dce9f8' : '#243950';
    labels.forEach(([name, lng, lat]) => {
      const [x, y] = pixel(project(lng, lat));
      ctx.strokeText(name, x + 3, y - 6);
      ctx.fillText(name, x + 3, y - 6);
    });
    if (!data) return;
    data.shapes.forEach((shape) => {
      if (shape.coords.length < 3) return;
      pathFor(shape.coords);
      ctx.closePath();
      ctx.fillStyle = col(shape.color);
      ctx.globalAlpha = 0.24;
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.strokeStyle = col(shape.color);
      ctx.lineWidth = 2;
      ctx.stroke();
    });
    if (data.line && data.line.length > 1) {
      pathFor(data.line);
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.lineWidth = 7;
      ctx.strokeStyle = 'white';
      ctx.stroke();
      ctx.lineWidth = 4;
      ctx.strokeStyle = col(data.lineColor);
      ctx.stroke();
    }

    markers.textContent = '';
    const groups = new Map();
    for (const p of data.pins) {
      if (!valid(p.lat, p.lng)) continue;
      const [x, y] = pixel(project(p.lng, p.lat));
      if (x < -20 || y < -20 || x > w + 20 || y > h + 20) continue;
      const key = data.cluster ? Math.floor(x / 56) + ':' + Math.floor(y / 56) : p.id;
      const group = groups.get(key) || [];
      group.push({ p, x, y });
      groups.set(key, group);
    }
    for (const group of groups.values()) {
      const button = document.createElement('button');
      const p = group[0].p;
      button.className = 'overview-pin';
      button.type = 'button';
      button.style.left = group.reduce((sum, item) => sum + item.x, 0) / group.length + 'px';
      button.style.top = group.reduce((sum, item) => sum + item.y, 0) / group.length + 'px';
      button.style.backgroundColor = col(p.color);
      button.setAttribute('aria-label', group.length > 1 ? 'Объекты: ' + group.length : p.title);
      button.textContent = group.length > 1 ? group.length : (p.order == null ? '•' : p.order);
      button.onclick = () => group.length > 1 ? bridge.cluster(JSON.stringify(group.map(({p}) => p.id))) : bridge.pin(p.id);
      markers.append(button);
    }
    if (data.me && valid(data.me[0], data.me[1])) {
      const [x, y] = pixel(project(data.me[1], data.me[0]));
      const marker = document.createElement('div');
      marker.className = 'me overview-position';
      marker.style.left = x + 'px';
      marker.style.top = y + 'px';
      markers.append(marker);
    }
  }

  function fitTo(locations) {
    if (!locations.length) return;
    const xs = locations.map(p => p[0]), ys = locations.map(p => p[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    center = [(minX + maxX) / 2, (minY + maxY) / 2];
    scale = Math.min(2.6, Math.max(0.1, (container.clientWidth - 80) / Math.max(20, maxX - minX)),
      Math.max(0.1, (container.clientHeight - 90) / Math.max(20, maxY - minY)));
    keepInside();
  }

  function render(next) {
    data = next;
    if (!atlas || !center) return;
    const key = JSON.stringify([next.center, next.zoom, next.fit && next.pins.map(p => [p.lat, p.lng])]);
    if (key !== cameraKey) {
      cameraKey = key;
      if (next.fit && next.pins.length) fitTo(next.pins.filter(p => valid(p.lat, p.lng)).map(p => project(p.lng, p.lat)));
      else if (next.center && valid(next.center[0], next.center[1])) {
        center = project(next.center[1], next.center[0]);
        scale = Math.min(3.5, Math.max(0.2, 2 ** ((next.zoom || 12) - atlas.zoom) / 2));
        keepInside();
      }
    }
    draw();
  }

  function zoom(factor, x = container.clientWidth / 2, y = container.clientHeight / 2) {
    const anchor = inverse(x, y);
    scale = Math.max(0.09, Math.min(5, scale * factor));
    center = [anchor[0] - (x - container.clientWidth / 2) / scale,
      anchor[1] - (y - container.clientHeight / 2) / scale];
    keepInside();
    draw();
  }

  [['+', 'Приблизить', 1.5], ['−', 'Отдалить', 1 / 1.5]].forEach(([label, title, factor]) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.setAttribute('aria-label', title);
    button.onclick = () => { if (center) zoom(factor); };
    controls.append(button);
  });
  if (window.ResizeObserver) new ResizeObserver(draw).observe(container);
  else window.addEventListener('resize', draw);
  canvas.addEventListener('wheel', e => {
    if (!center) return;
    e.preventDefault();
    zoom(Math.exp(-e.deltaY * 0.002), e.offsetX, e.offsetY);
  }, { passive: false });
  canvas.addEventListener('pointerdown', e => {
    if (!center) return;
    canvas.setPointerCapture(e.pointerId);
    points.set(e.pointerId, [e.offsetX, e.offsetY]);
    heldShape = points.size === 1 ? [e.offsetX, e.offsetY] : null;
  });
  canvas.addEventListener('pointermove', e => {
    const old = points.get(e.pointerId);
    if (!old) return;
    const now = [e.offsetX, e.offsetY];
    points.set(e.pointerId, now);
    if (heldShape && Math.hypot(now[0] - heldShape[0], now[1] - heldShape[1]) > 6) heldShape = null;
    if (points.size === 2) {
      const other = [...points.entries()].find(([id]) => id !== e.pointerId)[1];
      const before = Math.hypot(old[0] - other[0], old[1] - other[1]);
      if (before > 0) zoom(Math.hypot(now[0] - other[0], now[1] - other[1]) / before,
        (now[0] + other[0]) / 2, (now[1] + other[1]) / 2);
    } else {
      center[0] -= (now[0] - old[0]) / scale;
      center[1] -= (now[1] - old[1]) / scale;
      keepInside();
      draw();
    }
  });
  const finish = e => {
    if (e.type === 'pointerup' && heldShape && data) {
      for (let i = data.shapes.length - 1; i >= 0; i--) {
        const poly = data.shapes[i].coords.map(([lat, lng]) => pixel(project(lng, lat)));
        let inside = false;
        const [x, y] = heldShape;
        for (let j = 0, k = poly.length - 1; j < poly.length; k = j++) {
          const [ax, ay] = poly[j], [bx, by] = poly[k];
          if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) inside = !inside;
        }
        if (inside) { bridge.shape(data.shapes[i].index); break; }
      }
    }
    points.delete(e.pointerId);
    heldShape = null;
  };
  canvas.addEventListener('pointerup', finish);
  canvas.addEventListener('pointercancel', finish);

  Promise.all([
    fetch('overview.json').then(response => {
      if (!response.ok) throw new Error('Missing offline overview metadata');
      return response.json();
    }),
    new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = reject;
      image.src = 'overview.webp';
    }),
  ]).then(([metadata]) => {
    atlas = metadata;
    center = project(37.804, 48.008);
    scale = Math.max(0.2, Math.min(0.65, container.clientWidth / 1400));
    if (data) render(data); else draw();
    bridge.ready();
  }).catch(() => bridge.fail('Не удалось открыть офлайн-карту'));

  return { render };
}
