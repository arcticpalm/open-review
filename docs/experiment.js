(() => {
  'use strict';
  // The 57 target masses (MeV) and preprint errors (%) transcribed in
  // evidence/FND-0021-arcticpalm/run.py, rows 4–60. No submitted code runs here.
  const masses = [
    0.510999, 2.16, 4.7, 92.9, 105.658376, 139.57039, 497.611, 600,
    775.26, 775.11, 782.66, 838, 891.88, 895.56, 938.272089, 939.565422,
    957.78, 980, 1019.46, 1115.683, 1230, 1232, 1273, 1314.86,
    1318.2, 1383.8, 1403, 1515, 1570, 1650, 1650, 1670,
    1672.45, 1675, 1675, 1776.93, 1842, 1854, 1860, 1930,
    2006.86, 2018, 2090, 2112.2, 2252, 2297, 2317.8, 2792,
    3525.37, 3637.8, 4186, 5366.93, 10259.8, 80362, 91187.9, 125130,
    172600
  ];
  const errors = [
    0.0203, 0.1194, 0.0829, 0.175, 0.13, 0.0478, 0.0074, 0.0091,
    0.0023, 0.0171, 0.0097, 0.0004, 0.0029, 0.0211, 0.0641, 4.8362e-05,
    0.0053, 0.021, 0.0005, 0.0093, 0.0157, 0.0134, 0.1134, 0.0007,
    0.003, 0.0193, 0.0082, 0.0202, 0.0141, 0.0244, 0.0244, 0.0038,
    0.0023, 0.0107, 0.0107, 0.0769, 0.0032, 0.0239, 0.0124, 0.0144,
    0.0022, 0.0244, 0.0132, 0.0161, 0.004, 0.0089, 0.0091, 0.0135,
    0.0228, 0.0049, 0.1542, 0.0246, 0.0165, 0.384, 0.0004, 0.0451,
    0.4531
  ];

  // Enumerate ratios of 5-smooth numbers and test both energy branches for each target.
  function runSearch(size) {
    const limit = size === 0 ? 125 : 3125;
    const power = size === 0 ? 2 : 3;
    const roots = size === 2 ? [1, Math.sqrt(5), Math.sqrt(6)] : [1];
    const factors = [];
    for (let a = 1; a <= limit; a *= 2)
      for (let b = a; b <= limit; b *= 3)
        for (let c = b; c <= limit; c *= 5) factors.push(c);

    const expressions = new Set();
    for (let k = -power; k <= power; k++) {
      let pi = 1;
      for (let i = 0; i < Math.abs(k); i++) pi = k < 0 ? pi / Math.PI : pi * Math.PI;
      for (const a of factors) for (const b of factors) for (const r of roots)
        expressions.add(a / b * pi * r);
    }

    const scale = 120 * 0.51099895069 * 137.035999177 / (Math.PI * Math.PI);
    const rows = masses.map((target, i) => {
      let best = Infinity;
      for (const v of expressions) {
        const above = scale * (1 + 1 / v);
        const below = scale * v / (1 + v);
        best = Math.min(best, Math.abs(target - above), Math.abs(target - below));
      }
      const error = best / target * 100;
      return { target, error, paper: errors[i], match: error <= errors[i] };
    });
    const median = values => values.slice().sort((a,b) => a - b)[Math.floor(values.length / 2)];
    return { rows, count: expressions.size, wins: rows.filter(r => r.match).length,
      median: median(rows.map(r => r.error)), paper: median(errors) };
  }

  const trials = [...document.getElementById('trials').children];
  function experiment(index) {
    trials.forEach((b,i) => b.setAttribute('aria-pressed', i === index));
    const result = runSearch(index);
    for (const [value, label, bar] of [[result.median, 'error', 'measure'], [result.paper, 'paper-error', 'paper-bar']]) {
      document.getElementById(label).textContent = value.toFixed(4) + '%';
      document.getElementById(bar).style.width = (value / 0.025 * 100) + '%';
    }
    trials[index].textContent = result.count.toLocaleString('en-US');
    document.getElementById('observation').textContent =
      'The search matches or beats the preprint on ' + result.wins + ' of 57 masses (filled dots).';
    document.getElementById('mass-rows').replaceChildren(...result.rows.map(row => {
      const dot = document.createElement('i');
      if (row.match) dot.className = 'match-mass';
      dot.title = row.target + ' MeV · Search ' + row.error.toPrecision(4) + '% · Preprint ' + row.paper + '%';
      return dot;
    }));
  }
  trials.forEach((b,i) => b.onclick = () => experiment(i));
  experiment(1);
})();
