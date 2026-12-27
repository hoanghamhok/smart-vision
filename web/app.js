"use strict";
const $ = (id) => document.getElementById(id),
  all = (q) => Array.from(document.querySelectorAll(q));
const paths = {
  focus: "M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5 M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
  history: "M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5m4-1v5l3 2",
  chart: "M4 4v16h17M9 15v-4m5 4V5m5 10V8",
  external: "M6 18 18 6M7 6h11v11",
  chip: "M5 5h14v14H5zm4 4h6v6H9zm0-7v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  video: "M3 6h12v12H3z M15 10l6-4v12l-6-4",
  crop: "M5 2v15a2 2 0 0 0 2 2h15M2 5h15a2 2 0 0 1 2 2v15",
  expand: "M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
  user: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 6 0 0 1 16 0",
  bag: "M4 8h16l1 13H3ZM8 10V7a4 4 0 0 1 8 0v3",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2",
  bell: "M10 20a2 2 0 0 0 4 0M4 17h16l-2-4V9a6 6 0 0 0-12 0v4zM12 2v1",
  settings:
    "M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M12 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  upload: "M12 16V3m-6 6 6-6 6 6M3 16v5h18v-5",
  play: "M6 4v16l14-8Z",
  stop: "M5 5h14v14H5Z",
  shield: "M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM8 12l3 3 5-6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  close: "M5 5l14 14M5 19 19 5",
  download: "M12 3v13m-6-6 6 6 6-6M3 16v5h18v-5",
  check: "M4 12l5 5L20 6",
};
const icon = (k) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  paths[k] +
  '"/></svg>';
for (const el of all("[data-icon]")) el.innerHTML = icon(el.dataset.icon);
const labels = {
  idle: "Xem trước",
  loading: "Khởi tạo",
  running: "Đang chạy",
  saving: "Lưu clip",
  stopping: "Đang dừng",
  done: "Hoàn tất",
  stopped: "Đã dừng",
  error: "Có lỗi",
  new: "Chưa liên kết",
  moving: "Đang di chuyển",
  attended: "Có người bên cạnh",
  guarded: "Có người trông",
  waiting: "Đang chờ",
  alert: "Cảnh báo",
  pending: "Chờ xem",
  confirmed: "Đúng",
  false: "Báo sai",
};
const fmt = (t) => [Math.floor(t / 60), Math.floor(t % 60)].map((n) => String(n).padStart(2, "0")).join(":");
const date = (t) => new Date(t).toLocaleString("vi-VN");
const active = (s) => ["loading", "running", "stopping", "saving"].includes(s);
let cfg,
  source = "demo",
  upload = null,
  uploadedName = "",
  roi = null,
  drawing = false,
  origin = null,
  session = null,
  version = 0,
  busy = false,
  pending = false,
  snapshotURL = "",
  page = 0,
  opened = null,
  lastAlert = 0;
const show = (id, on) => ($(id).hidden = !on);
const txt = (id, value) => ($(id).textContent = value);
const node = (tag, cls = "", value = "") => {
  const e = document.createElement(tag);
  e.className = cls;
  e.textContent = value;
  return e;
};
const chip = (status) => node("span", "chip " + status, labels[status]);
let toastTimer;
function toast(message) {
  txt("toast", message);
  show("toast", true);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => show("toast", false), 4500);
}
function fail(e) {
  txt("feedback", e.message || String(e));
  show("feedback", true);
  toast(e.message || String(e));
}
async function api(route, data, method) {
  const opt = { method: method || (data ? "POST" : "GET"), cache: "no-store" };
  if (data instanceof FormData) opt.body = data;
  else if (data) {
    opt.headers = { "Content-Type": "application/json" };
    opt.body = JSON.stringify(data);
  }
  const res = await fetch("/api/" + route, opt);
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail;
    throw Error(typeof d === "string" ? d : "Kiểm tra lại các thông số và tệp video.");
  }
  return res.headers.get("content-type")?.startsWith("image") ? res.blob() : res.json();
}
function fit() {
  const img = $("screen"),
    box = $("viewport");
  if (!img.naturalWidth || img.hidden) return;
  const k = Math.min(box.clientWidth / img.naturalWidth, box.clientHeight / img.naturalHeight);
  $("stage").style.width = img.naturalWidth * k + "px";
  $("stage").style.height = img.naturalHeight * k + "px";
}
$("screen").onload = fit;
new ResizeObserver(fit).observe($("viewport"));
$("expand").onclick = () =>
  document.fullscreenElement ? document.exitFullscreen() : $("viewport").requestFullscreen();
function drawRoi() {
  show("selection", !!roi && !busy);
  show("clear", !!roi && !busy);
  if (roi) {
    const [x, y, r, b] = roi;
    Object.assign($("selection").style, {
      left: x * 100 + "%",
      top: y * 100 + "%",
      width: (r - x) * 100 + "%",
      height: (b - y) * 100 + "%",
    });
  }
}
function pen(on) {
  drawing = on;
  origin = null;
  $("stage").classList.toggle("draw", on);
  $("draw").classList.toggle("active", on);
  $("draw").querySelector("span").textContent = on ? "Hủy vẽ" : "Vẽ vùng";
}
$("draw").onclick = () => {
  pen(!drawing);
  if (drawing) toast("Kéo chuột trên hình để chọn vùng giám sát.");
};
$("clear").onclick = () => {
  roi = null;
  pen(false);
  drawRoi();
};
function point(e) {
  const b = $("stage").getBoundingClientRect();
  return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height].map((v) =>
    Math.min(1, Math.max(0, v)),
  );
}
$("stage").onpointerdown = (e) => {
  if (!drawing || busy) return;
  origin = point(e);
  $("stage").setPointerCapture(e.pointerId);
};
$("stage").onpointermove = (e) => {
  if (!origin) return;
  const [x, y] = origin,
    [a, b] = point(e);
  roi = [Math.min(x, a), Math.min(y, b), Math.max(x, a), Math.max(y, b)];
  drawRoi();
};
$("stage").onpointerup = (e) => {
  if (!origin) return;
  $("stage").onpointermove(e);
  if (roi[2] - roi[0] < 0.03 || roi[3] - roi[1] < 0.03) {
    roi = null;
    toast("Vùng quá nhỏ, hãy vẽ lại.");
  }
  pen(false);
  drawRoi();
};
$("stage").onpointercancel = () => {
  roi = null;
  pen(false);
  drawRoi();
};
function updateControls() {
  $("form").disabled = busy || pending;
  show("stop", busy);
  show("start", !busy);
  $("draw").disabled = busy || pending || $("screen").hidden;
  $("start").disabled = pending || !cfg || (source === "upload" && !upload);
  $("telegram").disabled = !cfg?.telegram || source === "demo";
  if ($("telegram").disabled) $("telegram").checked = false;
  txt(
    "telegramHint",
    source === "demo"
      ? "Video mẫu luôn tắt gửi ảnh."
      : cfg?.telegram
        ? "Chỉ bật khi bạn muốn gửi ảnh cảnh báo."
        : "Điền token và chat ID trong .env để sử dụng.",
  );
  txt("local", $("telegram").checked ? "Sẽ gửi ảnh cảnh báo qua Telegram" : "Xử lý và lưu trên máy");
  drawRoi();
}
$("telegram").onchange = updateControls;
function setSource(s) {
  source = s;
  pen(false);
  roi = null;
  for (const e of all("[data-source]")) e.classList.toggle("selected", e.dataset.source === s);
  show("demoInfo", s === "demo");
  show("uploader", s === "upload");
  show("cam", s === "camera");
  show("speedRow", s !== "camera");
  $("speed").value = s === "demo" ? "4" : "1";
  $("telegram").checked = false;
  txt(
    "sourceName",
    s === "demo"
      ? "ABODA · Phòng học"
      : s === "camera"
        ? "Webcam " + $("camera").value
        : uploadedName || "Video trên máy",
  );
  updateControls();
}
function resetView() {
  session = null;
  version = 0;
  lastAlert = 0;
  show("feedback", false);
  renderStatus({ status: "idle" });
  $("recent").replaceChildren(empty("Chưa có cảnh báo trong phiên này."));
  $("start").querySelector("span").textContent = "Bắt đầu giám sát";
}
async function preview() {
  resetView();
  show("notice", true);
  show("screen", false);
  txt("noticeText", "Đang đọc khung hình…");
  pending = true;
  updateControls();
  try {
    const blob = await api("preview", { source, upload, camera: +$("camera").value });
    if (snapshotURL) URL.revokeObjectURL(snapshotURL);
    snapshotURL = URL.createObjectURL(blob);
    $("screen").src = snapshotURL;
    show("screen", true);
    show("notice", false);
  } catch (e) {
    txt("noticeText", "Không có hình xem trước.");
    fail(e);
  } finally {
    pending = false;
    updateControls();
  }
}
async function chooseSource(s) {
  setSource(s);
  resetView();
  if (s === "demo" || (s === "upload" && upload)) return preview();
  show("screen", false);
  show("notice", true);
  updateControls();
  txt(
    "noticeText",
    s === "camera" ? "Bấm Xem thử để mở webcam và chọn vùng." : "Chọn một tệp video để xem trước.",
  );
}
for (const e of all("[data-source]")) e.onclick = () => chooseSource(e.dataset.source);
for (let i = 0; i <= 8; i++) $("camera").add(new Option(String(i), String(i)));
$("camera").onchange = () => chooseSource("camera");
$("snap").onclick = () => {
  roi = null;
  preview();
};
$("choose").onclick = () => $("file").click();
$("file").onchange = async () => {
  const f = $("file").files[0];
  if (!f) return;
  $("file").value = "";
  if (f.size > 1073741824) {
    fail(Error("Video vượt quá 1 GB."));
    return;
  }
  pending = true;
  updateControls();
  const label = $("choose").querySelector("span");
  label.textContent = "Đang nạp video…";
  try {
    const form = new FormData();
    form.append("file", f);
    const r = await api("upload", form);
    upload = r.upload;
    uploadedName = r.title;
    txt("sourceName", r.title);
    roi = null;
    await preview();
  } catch (e) {
    fail(e);
  } finally {
    label.textContent = uploadedName || "Chọn video · tối đa 1 GB";
    pending = false;
    updateControls();
  }
};
function words() {
  return [
    ...new Set(
      $("prompts")
        .value.split(/[,;\n]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  ];
}
function counts() {
  const n = words().length;
  txt("promptTotal", n + "/12");
  txt("classTotal", all("#classes [aria-pressed=true]").length + "/" + all("#classes button").length);
  $("promptTotal").style.color = n > 12 ? "var(--alert)" : "var(--muted)";
}
$("prompts").oninput = counts;
for (const id of ["selectAll", "selectNone"]) {
  $(id).onclick = () => {
    for (const b of all("#classes button")) b.setAttribute("aria-pressed", id === "selectAll");
    counts();
  };
}
function sliders() {
  txt("worldOut", $("worldConfidence").value + "%");
  txt("confOut", $("confidence").value + "%");
  txt("radiusOut", $("radius").value + "%");
}
$("worldConfidence").oninput = $("confidence").oninput = $("radius").oninput = sliders;
sliders();
$("start").onclick = async () => {
  const classes = all("#classes [aria-pressed=true]").map((e) => +e.dataset.id);
  const prompts = words(),
    background = $("background").checked;
  if (!classes.length && !prompts.length && !background)
    return fail(Error("Chọn đồ vật, nhập tên hoặc bật tìm vật chưa xác định."));
  if (prompts.length > 12 || prompts.some((w) => !/^\p{L}[\p{L}\p{N}_ '’\-]{0,47}$/u.test(w)))
    return fail(Error("Nhập tối đa 12 tên, mỗi tên bắt đầu bằng chữ và dài tối đa 48 ký tự."));
  if (+$("timeout").value < 1 || +$("timeout").value > 600)
    return fail(Error("Thời gian chờ cần từ 1 đến 600 giây."));
  pen(false);
  pending = true;
  updateControls();
  const options = {
    source,
    camera: +$("camera").value,
    upload: source === "upload" ? upload : null,
    timeout: +$("timeout").value,
    classes,
    prompts,
    background,
    world_confidence: +$("worldConfidence").value / 100,
    roi,
    speed: source === "camera" ? 1 : +$("speed").value,
    confidence: +$("confidence").value / 100,
    radius: +$("radius").value / 100,
    require_owner: $("owner").checked,
    telegram: $("telegram").checked,
  };
  try {
    const r = await api("start", options);
    resetView();
    session = r.run_id;
    renderStatus(r);
    pollSoon();
  } catch (e) {
    fail(e);
  } finally {
    pending = false;
    updateControls();
  }
};
$("stop").onclick = async () => {
  try {
    renderStatus(await api("stop", {}));
  } catch (e) {
    fail(e);
  }
};
function empty(value) {
  return node("div", "empty", value);
}
function renderStatus(s) {
  busy = active(s.status);
  const items = s.items || [];
  txt("status", labels[s.status]);
  $("status").className = "status " + s.status;
  show("loading", busy && (!s.version || s.status === "saving"));
  txt(
    "loadText",
    s.status === "saving"
      ? "Đang lưu clip…"
      : s.status === "stopping"
        ? "Đang dừng…"
        : "Đang khởi tạo mô hình…",
  );
  $("stop").disabled = ["stopping", "saving"].includes(s.status);
  if (!busy && s.run_id) $("start").querySelector("span").textContent = "Chạy lại";
  if (s.error) {
    txt("feedback", s.error);
    show("feedback", true);
  }
  txt("time", s.version ? fmt(s.seconds) + (s.duration ? " / " + fmt(s.duration) : "") : "--:-- / --:--");
  $("progress").style.width = (s.duration ? Math.min(100, (100 * (s.seconds || 0)) / s.duration) : 0) + "%";
  txt("people", s.people || 0);
  txt("items", items.length);
  txt("alerts", s.events || 0);
  txt("waiting", items.filter((o) => o.state === "waiting").length);
  txt("performance", s.device ? s.device + " · " + (s.fps || 0) + " FPS" : "");
  if (s.version && s.version !== version) {
    version = s.version;
    $("screen").src = "/api/frame?v=" + version + "&run=" + s.run_id;
    show("screen", true);
    show("notice", false);
  }
  $("tracks").replaceChildren(
    ...(items.length
      ? items.map((o) => {
          const row = node("div", "object"),
            body = node("div", "body");
          body.append(
            node("strong", "", (o.label || cfg.classes[o.kind]) + " #" + o.id),
            node(
              "small",
              "",
              (o.owner ? "Liên kết P" + o.owner : "Chưa có người liên kết") +
                " · " +
                (o.method === "Background"
                  ? "Trừ nền"
                  : o.method + " · " + Math.round(o.confidence * 100) + "%"),
            ),
          );
          row.append(body);
          if (o.alone)
            row.append(node("span", "mono", o.alone.toFixed(1) + " / " + s.options.timeout + " giây"));
          row.append(chip(o.state));
          return row;
        })
      : [empty("Chưa thấy đồ vật trong vùng giám sát.")]),
  );
  if (s.events > lastAlert) {
    toast("Có cảnh báo mới. Mở lịch sử để xem ảnh và clip.");
    lastAlert = s.events;
    refreshEvents();
  }
  updateControls();
}
function restore(s) {
  session = s.run_id;
  version = 0;
  const o = s.options;
  if (o.upload) {
    upload = o.upload;
    uploadedName = s.title;
  }
  setSource(o.source);
  txt("sourceName", s.title);
  roi = o.roi;
  $("camera").value = o.camera;
  $("timeout").value = o.timeout;
  $("speed").value = o.speed;
  $("prompts").value = o.prompts.join(", ");
  $("background").checked = o.background;
  $("worldConfidence").value = Math.round(o.world_confidence * 100);
  $("confidence").value = Math.round(o.confidence * 100);
  $("radius").value = Math.round(o.radius * 100);
  sliders();
  $("owner").checked = o.require_owner;
  $("telegram").checked = o.telegram;
  for (const b of all("#classes button")) b.setAttribute("aria-pressed", o.classes.includes(+b.dataset.id));
  counts();
  lastAlert = s.events || 0;
  renderStatus(s);
  refreshEvents();
}
let timer,
  polling = false;
function pollSoon() {
  clearTimeout(timer);
  timer = setTimeout(poll, 50);
}
async function poll() {
  if (polling) return;
  polling = true;
  try {
    const s = await api("status");
    $("network").classList.add("online");
    txt("networkText", "Đã kết nối");
    if (active(s.status) && session !== s.run_id) restore(s);
    else if (session && s.run_id === session && busy) {
      renderStatus(s);
      if (!busy) refreshEvents();
    } else if (busy && !active(s.status) && session !== s.run_id) {
      busy = false;
      await chooseSource(source);
    }
  } catch (e) {
    $("network").classList.remove("online");
    txt("networkText", "Mất kết nối");
  } finally {
    polling = false;
    clearTimeout(timer);
    timer = setTimeout(poll, busy ? 100 : 2000);
  }
}
function row(e) {
  const r = node("button", "event"),
    im = node("img"),
    body = node("div", "body");
  im.alt = "";
  im.loading = "lazy";
  im.src = "/api/media/" + e.id + "/jpg";
  body.append(
    node("strong", "", e.kind + " #" + e.item_id + " · " + fmt(e.seconds)),
    node("small", "", e.title),
  );
  r.append(im, body, node("small", "when", date(e.created)), chip(e.review));
  const arrow = node("i");
  arrow.innerHTML = icon("arrow");
  r.append(arrow);
  r.onclick = () => detail(e);
  return r;
}
async function refreshEvents() {
  try {
    const f = $("filter").value;
    const data = await api("events?limit=10&offset=" + 10 * page + (f ? "&review=" + f : ""));
    const c = data.summary,
      total = c.pending + c.confirmed + c.false;
    txt("badge", c.pending);
    show("badge", c.pending > 0);
    txt(
      "totals",
      total +
        " sự kiện  ·  " +
        c.pending +
        " chờ xem  ·  " +
        c.confirmed +
        " đúng  ·  " +
        c.false +
        " báo sai",
    );
    const rows = data.events;
    if (page && !rows.length) {
      page--;
      return refreshEvents();
    }
    $("all").replaceChildren(...(rows.length ? rows.map(row) : [empty("Chưa có sự kiện phù hợp.")]));
    $("prev").disabled = page === 0;
    $("next").disabled = (page + 1) * 10 >= (f ? c[f] : total);
    txt("page", "Trang " + (page + 1));
    if (session) {
      const recent = (await api("events?limit=5&run_id=" + session)).events;
      $("recent").replaceChildren(
        ...(recent.length ? recent.map(row) : [empty("Chưa có cảnh báo trong phiên này.")]),
      );
    }
  } catch (e) {
    console.warn(e.message);
  }
}
function detail(e) {
  opened = e;
  txt("eventName", e.kind + " #" + e.item_id + " · " + fmt(e.seconds));
  const url = "/api/media/" + e.id + "/",
    media = $("media"),
    links = $("links");
  const img = node("img");
  img.src = url + "jpg";
  img.alt = "Ảnh tại thời điểm cảnh báo";
  media.replaceChildren(img);
  const tg = { sent: "Đã gửi Telegram", failed: "Gửi Telegram thất bại", sending: "Đang gửi Telegram" };
  txt(
    "facts",
    [
      e.title,
      date(e.created),
      e.alone + " giây không có người ở gần",
      e.owner ? "Liên kết P" + e.owner : "Chưa liên kết",
      e.method === "Background" ? "Trừ nền" : e.method + " · " + Math.round(e.confidence * 100) + "% tin cậy",
      tg[e.telegram],
    ]
      .filter(Boolean)
      .join(" · "),
  );
  links.replaceChildren();
  const dl = (type, label) => {
    const a = node("a", "", label);
    a.href = url + type;
    a.download = "smart-vision-" + e.id + "." + type;
    links.append(a);
  };
  dl("jpg", "Tải ảnh");
  if (e.clip === "ready") {
    const toggle = node("button", "", "Xem clip");
    toggle.onclick = () => {
      if (media.firstChild === img) {
        const v = node("video");
        v.controls = true;
        v.src = url + "mp4";
        media.replaceChildren(v);
        v.play().catch(() => {});
        toggle.textContent = "Xem ảnh";
      } else {
        media.replaceChildren(img);
        toggle.textContent = "Xem clip";
      }
    };
    links.append(toggle);
    dl("mp4", "Tải clip");
  } else {
    links.append(node("span", "hint", e.clip === "encoding" ? "Đang lưu clip…" : "Lỗi tạo clip"));
  }
  for (const b of all("[data-review]")) b.classList.toggle("selected", b.dataset.review === e.review);
  if (!$("detail").open) $("detail").showModal();
}
$("close").onclick = () => $("detail").close();
$("detail").onclose = () => {
  opened = null;
  $("media").replaceChildren();
};
for (const b of all("[data-review]"))
  b.onclick = async () => {
    try {
      await api("events/" + opened.id, { review: b.dataset.review }, "PATCH");
      $("detail").close();
      toast("Đã lưu đánh giá.");
      refreshEvents();
    } catch (e) {
      $("detail").close();
      fail(e);
    }
  };
function tab(history) {
  show("history", history);
  show("live", !history);
  $("historyTab").classList.toggle("current", history);
  $("liveTab").classList.toggle("current", !history);
  window.scrollTo(0, 0);
  refreshEvents();
  fit();
}
$("historyTab").onclick = $("seeAll").onclick = () => tab(true);
$("liveTab").onclick = () => tab(false);
$("filter").onchange = () => {
  page = 0;
  refreshEvents();
};
$("next").onclick = () => {
  page++;
  refreshEvents();
};
$("prev").onclick = () => {
  page--;
  refreshEvents();
};
async function init() {
  cfg = await api("config");
  $("report").href = cfg.report;
  for (const [id, name] of Object.entries(cfg.classes)) {
    const b = node("button"),
      i = node("i");
    i.innerHTML = icon("check");
    b.append(i, name);
    b.dataset.id = id;
    b.setAttribute("aria-pressed", "true");
    b.onclick = () => {
      b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
      counts();
    };
    $("classes").append(b);
  }
  $("prompts").value = cfg.prompts.join(", ");
  for (const [vi, en] of Object.entries(cfg.vocabulary)) {
    const b = node("button", "", vi);
    b.title = en;
    b.onclick = () => {
      const terms = words();
      if (terms.includes(vi)) return;
      if (terms.length >= 12) return toast("Đã đủ 12 tên.");
      $("prompts").value = [...terms, vi].join(", ");
      counts();
    };
    $("suggestions").append(b);
  }
  counts();
  const s = await api("status");
  if (s.run_id) restore(s);
  else await chooseSource("demo");
  refreshEvents();
  poll();
  setInterval(async () => {
    if (!$("history").hidden || busy) refreshEvents();
    if (opened && opened.clip === "encoding") {
      const key = opened.id;
      const rows = (await api("events?limit=200&run_id=" + opened.run_id)).events;
      const updated = rows.find((e) => e.id === key);
      if (opened?.id === key && updated && updated.clip !== "encoding") detail(updated);
    }
  }, 2500);
}
init().catch(fail);
