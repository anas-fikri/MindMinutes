/* @ds-bundle: {"format":4,"namespace":"MindMinutes","components":[]} */
/* MindMinutes helper: ikon garis bergaya Lucide (24px grid, stroke 2) untuk preview. Implementasi produksi memakai lucide-react. */
window.MindMinutes = (function () {
  var P = {
    "check": ["M20 6 9 17l-5-5"],
    "clock": ["c:12,12,10", "M12 6v6l4 2"],
    "x": ["M18 6 6 18", "M6 6l12 12"],
    "at-sign": ["c:12,12,4", "M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8"],
    "audio-waveform": ["M2 13a2 2 0 0 0 2-2V7a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0V4a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0v-4a2 2 0 0 1 2-2"],
    "user-check": ["M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2", "c:9,7,4", "m16 11 2 2 4-4"],
    "circle-help": ["c:12,12,10", "M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3", "M12 17h.01"],
    "gavel": ["m14.5 12.5-8 8a2.1 2.1 0 1 1-3-3l8-8", "m16 16 6-6", "m8 8 6-6", "m9 7 8 8", "m21 11-8-8"],
    "list-checks": ["m3 17 2 2 4-4", "m3 7 2 2 4-4", "M13 6h8", "M13 12h8", "M13 18h8"],
    "star": ["M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2-6.2 3.2L7 14.1 2 9.3l6.9-1z"],
    "server": ["r:2,2,20,8", "r:2,14,20,8", "M6 6h.01", "M6 18h.01"],
    "sparkles": ["M9.9 15.5a2 2 0 0 0-1.4-1.4l-6.1-1.6a.5.5 0 0 1 0-1l6.1-1.6a2 2 0 0 0 1.4-1.4l1.6-6.1a.5.5 0 0 1 1 0l1.6 6.1a2 2 0 0 0 1.4 1.4l6.1 1.6a.5.5 0 0 1 0 1l-6.1 1.6a2 2 0 0 0-1.4 1.4l-1.6 6.1a.5.5 0 0 1-1 0z", "M20 3v4", "M22 5h-4"],
    "timer": ["M10 2h4", "M12 14l3-3", "c:12,14,8"],
    "shield": ["M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.7 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.6 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1z"],
    "mic": ["M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z", "M19 10v2a7 7 0 0 1-14 0v-2", "M12 19v3"],
    "pause": ["r:6,4,4,16", "r:14,4,4,16"],
    "square": ["r:5,5,14,14"],
    "notebook-pen": ["M13.4 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7.4", "M2 6h4", "M2 10h4", "M2 14h4", "M2 18h4", "M21.4 5.6a1 1 0 1 0-3-3l-5 5a2 2 0 0 0-.5.9l-.8 2.9a.5.5 0 0 0 .6.6l2.9-.8a2 2 0 0 0 .9-.5z"],
    "messages-square": ["M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z", "M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"],
    "triangle-alert": ["m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3", "M12 9v4", "M12 17h.01"],
    "play": ["M6 3l14 9-14 9z"],
    "calendar": ["r:3,4,18,18", "M16 2v4", "M8 2v4", "M3 10h18"],
    "user": ["c:12,7,4", "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"],
    "user-plus": ["c:9,7,4", "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2", "M19 8v6", "M22 11h-6"],
    "download": ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "m7 10 5 5 5-5", "M12 15V3"],
    "trash": ["M3 6h18", "M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6", "M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"],
    "pen": ["M21.2 6.8a1 1 0 0 0-4-4L3.8 16.2a2 2 0 0 0-.5.8l-1.3 4.4a.5.5 0 0 0 .6.6l4.4-1.3a2 2 0 0 0 .8-.5z"],
    "volume": ["M11 5 6 9H2v6h4l5 4z", "M15.5 8.5a5 5 0 0 1 0 7", "M19 5a10 10 0 0 1 0 14"],
    "corner-down-left": ["m9 10-5 5 5 5", "M20 4v7a4 4 0 0 1-4 4H4"]
  };
  function el(p) {
    if (p.indexOf("c:") === 0) { var c = p.slice(2).split(","); return '<circle cx="' + c[0] + '" cy="' + c[1] + '" r="' + c[2] + '"/>'; }
    if (p.indexOf("r:") === 0) { var r = p.slice(2).split(","); return '<rect x="' + r[0] + '" y="' + r[1] + '" width="' + r[2] + '" height="' + r[3] + '" rx="2"/>'; }
    return '<path d="' + p + '"/>';
  }
  function icon(name, cls) {
    var parts = P[name] || P["circle-help"];
    return '<svg class="mm-icon ' + (cls || "") + '" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + parts.map(el).join("") + "</svg>";
  }
  function hydrate(root) {
    var nodes = (root || document).querySelectorAll("[data-icon]");
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      var tmp = document.createElement("span");
      tmp.innerHTML = icon(n.getAttribute("data-icon"), n.getAttribute("data-cls"));
      n.parentNode.replaceChild(tmp.firstChild, n);
    }
  }
  return { icon: icon, hydrate: hydrate, icons: Object.keys(P) };
})();
