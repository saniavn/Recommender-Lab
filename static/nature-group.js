/* Nature is a container region, the same way Animals holds Cats and Dogs:
 * Ocean and Volcano are no longer regions of their own, they sit inside
 * Nature as sub-circles.
 *
 * Every map page draws its own cells, so this file only provides
 *   - the shared 8-region layout (MAP_ZONES),
 *   - parentStatus(): Nature's colour from its own status + its sub-circles,
 *   - layout(): where to put the "Nature" name and the sub-circles so they
 *     stay inside the Nature cell and don't overlap.
 * Each page then draws the circles in its own style.
 */
(function () {
  // Ocean and Volcano are gone as cells; Nature takes the bottom-right corner
  // so it has room for its sub-circles. Coordinates are in the 520x520 map.
  const MAP_ZONES = [
    { name: "Space",   x: 70,  y: 85 },
    { name: "Sports",  x: 260, y: 35 },
    { name: "Animals", x: 215, y: 235 },
    { name: "Art",     x: 45,  y: 340 },
    { name: "Food",    x: 430, y: 170 },
    { name: "Humor",   x: 120, y: 465 },
    { name: "Dance",   x: 255, y: 455 },
    { name: "Nature",  x: 425, y: 390 },
  ];

  const SUBS = ["Ocean", "Volcano"];

  // Same rule as Animals: all known parts agree -> that colour, otherwise
  // yellow (mixed). Nothing known -> white.
  function parentStatus(list) {
    const known = (list || []).filter((s) => s && s !== "unknown");
    if (!known.length) return "unknown";
    return known.every((s) => s === known[0]) ? known[0] : "mixed";
  }

  // statusMap like { Nature: "like", Ocean: "like", Volcano: undefined }
  function natureStatus(statusMap) {
    const m = statusMap || {};
    return parentStatus([m.Nature, m.Ocean, m.Volcano]);
  }

  function inside(pt, poly) {
    let ins = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1];
      if (yi > pt[1] !== yj > pt[1] &&
          pt[0] < ((xj - xi) * (pt[1] - yi)) / (yj - yi) + xi) ins = !ins;
    }
    return ins;
  }

  function edgeDist(p, poly) {
    let min = Infinity;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [x1, y1] = poly[j], [x2, y2] = poly[i];
      const dx = x2 - x1, dy = y2 - y1, len = dx * dx + dy * dy;
      let t = len ? ((p[0] - x1) * dx + (p[1] - y1) * dy) / len : 0;
      t = Math.max(0, Math.min(1, t));
      min = Math.min(min, Math.hypot(p[0] - (x1 + t * dx), p[1] - (y1 + t * dy)));
    }
    return min;
  }

  function centroid(poly) {
    let a = 0, x = 0, y = 0;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const f = poly[j][0] * poly[i][1] - poly[i][0] * poly[j][1];
      a += f; x += (poly[j][0] + poly[i][0]) * f; y += (poly[j][1] + poly[i][1]) * f;
    }
    a *= 3;
    return a ? [x / a, y / a] : poly[0];
  }

  /* cell:   the Nature polygon from voronoi.cellPolygon()
   * opts.radii:  wanted radius of each sub-circle, in order (Ocean, Volcano…)
   * opts.labelH: height of the "Nature" name (≈ its font size)
   * opts.labelW: width of the name
   * opts.pad:    space kept free around circles (default 6)
   * Returns { label: {x, y}, spots: [{x, y, r}, …] } */
  function layout(cell, opts) {
    const o = opts || {};
    const pad = o.pad == null ? 6 : o.pad;
    const labelH = o.labelH || 14, labelW = o.labelW || 50;
    const c = centroid(cell);

    // Name near the top of the cell, like the Animals label.
    const minY = Math.min(...cell.map((p) => p[1]));
    let ly = c[1];
    for (let y = minY; y <= c[1]; y += 1) {
      if (inside([c[0], y], cell) && edgeDist([c[0], y], cell) > labelH * 0.6) {
        ly = Math.min(y + labelH * 0.9, c[1]);
        break;
      }
    }
    const label = { x: c[0], y: ly };
    const band = { x0: c[0] - labelW / 2 - pad, x1: c[0] + labelW / 2 + pad,
                   y0: ly - labelH / 2 - pad, y1: ly + labelH / 2 + pad };

    // Aim the circles at the middle of what's left below the name.
    const maxY = Math.max(...cell.map((p) => p[1]));
    const target = [c[0], (band.y1 + maxY) / 2];

    const x0 = Math.min(...cell.map((p) => p[0]));
    const x1 = Math.max(...cell.map((p) => p[0]));

    // Every point where a circle of radius r fits in the cell, clear of the name.
    function fits(r) {
      const out = [];
      for (let x = x0; x <= x1; x += 3) {
        for (let y = band.y1; y <= maxY; y += 3) {
          if (!inside([x, y], cell)) continue;
          if (edgeDist([x, y], cell) < r + pad) continue;
          const bx = Math.max(band.x0 - x, 0, x - band.x1);
          const by = Math.max(band.y0 - y, 0, y - band.y1);
          if (Math.hypot(bx, by) < r) continue;
          out.push([x, y]);
        }
      }
      return out;
    }

    const radii = o.radii || [];
    // Shrink every circle together until they all fit side by side.
    for (let s = 1; s > 0.3; s *= 0.93) {
      const rs = radii.map((r) => r * s);
      const spots = place(rs);
      if (spots) return { label, spots };
    }
    return { label, spots: radii.map((r) => ({ x: target[0], y: target[1], r: r * 0.3 })) };

    function place(rs) {
      const cands = rs.map(fits);
      if (cands.some((c) => !c.length)) return null;
      if (rs.length === 2) {
        // Pick the pair whose middle is closest to the target, so the two
        // circles sit together in the centre instead of one hogging it.
        let best = null;
        for (const a of cands[0]) {
          for (const b of cands[1]) {
            if (a[1] > b[1]) continue; // first sub (Ocean) sits above the second
            const gap = Math.hypot(a[0] - b[0], a[1] - b[1]) - (rs[0] + rs[1] + pad);
            if (gap < 0) continue;
            // centred, and snug together (but never touching)
            const d = Math.hypot((a[0] + b[0]) / 2 - target[0], (a[1] + b[1]) / 2 - target[1]) +
                      gap * 0.8;
            if (!best || d < best.d) best = { a, b, d };
          }
        }
        return best && [{ x: best.a[0], y: best.a[1], r: rs[0] },
                        { x: best.b[0], y: best.b[1], r: rs[1] }];
      }
      const spots = [];
      for (let i = 0; i < rs.length; i++) {
        let best = null;
        for (const p of cands[i]) {
          if (spots.some((q) => Math.hypot(p[0] - q.x, p[1] - q.y) < q.r + rs[i] + pad)) continue;
          const d = Math.hypot(p[0] - target[0], p[1] - target[1]);
          if (!best || d < best.d) best = { p, d };
        }
        if (!best) return null;
        spots.push({ x: best.p[0], y: best.p[1], r: rs[i] });
      }
      return spots;
    }
  }

  const DEF_FILL   = { like: "#bbf7d0", dislike: "#fecaca", mixed: "#fef9c3", unknown: "#ffffff" };
  const DEF_STROKE = { like: "#86efac", dislike: "#fca5a5", mixed: "#fde68a", unknown: "#cbd5e1" };
  const DEF_TEXT   = { like: "#15803d", dislike: "#dc2626", mixed: "#854d0e", unknown: "#64748b" };

  /* Draw the "Nature" name and its sub-circles into a d3 selection.
   *   sel   d3 selection (svg or g) to draw into
   *   cell  the Nature polygon
   *   o.subs        [{name, status}] — defaults to Ocean + Volcano, unknown
   *   o.radius      wanted circle radius (number, or one per sub)
   *   o.nameSize    font size of "Nature"; o.subSize: max font size in circles
   *   o.nameColor   colour of "Nature"; o.font / o.weight: font family/weight
   *   o.fill / o.stroke / o.text   colour per status; o.strokeWidth
   *   o.showName    false = don't draw the name (page draws it itself)
   *   o.showUnknown true = also draw circles nobody has rated yet. By default
   *                 they are hidden, the same way Cats/Dogs only appear in
   *                 Animals once rated; with no circles left, "Nature" is
   *                 drawn as a plain centred label like every other region.
   *   o.plainDy     y offset for that plain label (match the page's labels)
   * Returns { name, circles: [{sub, circle, text, spot}], label, spots }. */
  function draw(sel, cell, opts) {
    const o = opts || {};
    const subs = (o.subs || SUBS.map((n) => ({ name: n, status: "unknown" })))
      .filter((s) => o.showUnknown || (s.status && s.status !== "unknown"));
    const nameSize = +o.nameSize || 12;
    const font = o.font || "Nunito, sans-serif";
    const weight = o.weight || "900";

    // Nothing rated inside Nature yet: plain label, placed like the others.
    if (!subs.length) {
      const mx = cell.reduce((a, p) => a + p[0], 0) / cell.length;
      const my = cell.reduce((a, p) => a + p[1], 0) / cell.length;
      const name = o.showName === false ? null : sel.append("text")
        .attr("x", mx).attr("y", my + (+o.plainDy || 0))
        .attr("text-anchor", "middle").attr("dominant-baseline", "middle")
        .attr("font-family", font).attr("font-size", nameSize)
        .attr("font-weight", weight)
        .attr("fill", o.nameColor || "#1e293b")
        .style("pointer-events", "none")
        .text("Nature");
      return { name, circles: [], label: { x: mx, y: my }, spots: [] };
    }
    const fill = o.fill || DEF_FILL, stroke = o.stroke || DEF_STROKE, text = o.text || DEF_TEXT;
    const radii = subs.map((_, i) =>
      Array.isArray(o.radius) ? o.radius[i] : (o.radius || 32) * (i === 0 ? 1 : 0.9));

    const L = layout(cell, {
      radii,
      labelH: o.showName === false ? 0 : nameSize,
      labelW: o.showName === false ? 0 : nameSize * 0.62 * 6 + 8,
      pad: o.pad,
    });

    let name = null;
    if (o.showName !== false) {
      name = sel.append("text")
        .attr("x", L.label.x).attr("y", L.label.y)
        .attr("text-anchor", "middle").attr("dominant-baseline", "middle")
        .attr("font-family", font).attr("font-size", nameSize)
        .attr("font-weight", weight)
        .attr("fill", o.nameColor || "#1e293b")
        .style("pointer-events", "none")
        .text("Nature");
    }

    const circles = subs.map((sub, i) => {
      const sp = L.spots[i];
      const st = sub.status || "unknown";
      const circle = sel.append("circle")
        .attr("cx", sp.x).attr("cy", sp.y).attr("r", sp.r)
        .attr("fill", fill[st] || fill.unknown)
        .attr("stroke", stroke[st] || stroke.unknown)
        .attr("stroke-width", o.strokeWidth || 2)
        .attr("data-sub", sub.name);
      // Shrink the word if it would spill out of a small circle.
      const fs = Math.min(+o.subSize || nameSize, (sp.r * 1.7) / (0.62 * sub.name.length));
      const t = sel.append("text")
        .attr("x", sp.x).attr("y", sp.y)
        .attr("text-anchor", "middle").attr("dominant-baseline", "middle")
        .attr("font-family", font).attr("font-size", fs.toFixed(1))
        .attr("font-weight", weight)
        .attr("fill", text[st] || text.unknown)
        .style("pointer-events", "none")
        .text(sub.name);
      return { sub, circle, text: t, spot: sp };
    });
    return { name, circles, label: L.label, spots: L.spots };
  }

  window.NatureGroup = { MAP_ZONES, SUBS, parentStatus, natureStatus, layout, draw };
})();
