// The series come from the frozen reproduction run. No live queries or simulated browser data.
(() => {
  const canvas = document.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const colors = ['#78ead2', '#f5b082', '#c3a4fc'];
  const buttons = [...document.querySelectorAll('.plots button')];
  const views = [
    {
      names: ['JPL best fit', 'Comparison at 64 AU'],
      ticks: ['0', '50k', '100k years'],
      caption: 'The resonant angle swings back and forth about four times in 100,000 years. Move the orbit’s semimajor axis from 62.65 to 64 astronomical units and the angle sweeps through the full circle about 20 times.'
    },
    {
      names: ['¼-year steps', '½-year steps'],
      ticks: ['Best fit', '16', '32'],
      caption: 'Each pair shows the total unwrapped angle span for one starting orbit over 10 million years. All stayed below a full circle. Look at orbit 16, where the two step sizes disagree most.'
    },
    {
      names: ['¼-year steps', '½-year steps', '⅛-year steps'],
      ticks: ['0', '5M', '10M years'],
      caption: 'Orbit 16, in 50,000-year windows. The vertical bands show the sampled minimum and maximum angles. Only the coarsest run reaches the upper half of the chart.'
    }
  ];
  let mode = 0;
  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight, scale = window.devicePixelRatio || 1;
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.scale(scale, scale);
    const x = n => 44 + (w - 58) * n;
    const y = v => h - 39 - (h - 62) * v / 360;
    function line(a, b, endX, endY, color, width = 1) {
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.beginPath();
      ctx.moveTo(a,b);
      ctx.lineTo(endX,endY);
      ctx.stroke();
    }
    function label(value, left, top, align = 'right') {
      ctx.textAlign = align;
      ctx.fillStyle = '#b8c4df';
      ctx.font = '11px monospace';
      ctx.fillText(value, left, top);
    }
    for (let v = 0; v <= 360; v += 90) {
      line(44, y(v), w-14, y(v), '#303d53');
      label(v + '°', 36, y(v) + 4);
    }
    const {short, runs, edge} = simulations;
    if (mode === 0) {
      for (const j of [1,0]) {
        for (let k = 1; k < short.length; k++) {
          const a = short[k-1][j], b = short[k][j];
          if (Math.abs(a-b) >= 180) continue; // Never connect across a wrap at 360°.
          line(x((k-1)/(short.length-1)), y(a), x(k/(short.length-1)), y(b),
               j ? colors[1] + '99' : colors[0], j ? 1 : 2.6);
        }
      }
    } else if (mode === 1) {
      runs.forEach((series,j) => series.forEach((span,i) => {
        const center = x(i/(series.length-1)) + (j ? -1 : 1) * Math.min(2.6, w/170);
        line(center, y(0), center, y(span), colors[1-j], Math.min(4, (w-58)/90));
      }));
    } else {
      for (const j of [0,2,1]) {
        edge[j].forEach(([lo,hi],i) => {
          const center = x((i+.5)/edge[j].length);
          line(center, y(lo), center, y(hi), colors[[1,0,2][j]] + '99', (w-56)/edge[j].length);
        });
      }
    }
    views[mode].ticks.forEach((s,i) => label(s, x(i/2), h-14, ['left','center','right'][i]));
  }
  function choose(i) {
    mode = i;
    document.getElementById('key').replaceChildren(...views[i].names.map((name,j) => {
      const span = document.createElement('span');
      span.style.color = colors[j];
      span.textContent = '● ' + name;
      return span;
    }));
    document.getElementById('caption').textContent = views[i].caption;
    buttons.forEach((b,j) => b.setAttribute('aria-pressed', j === mode));
    draw();
  }
  buttons.forEach((b,i) => b.onclick = () => choose(i));
  window.addEventListener('resize', draw);
  choose(0);
})();
