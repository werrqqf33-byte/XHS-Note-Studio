"use strict";
const $ = (id) => document.getElementById(id);
const val = (id) => $(id).value.trim();
const pageButtons = [...document.querySelectorAll("nav [data-page]")];
const nonce = document.querySelector('meta[name="studio"]').content;
// A static copy of this UI must never POST user content to a web host.
const localStudio = location.protocol === "http:" &&
  location.hostname === "127.0.0.1" && /^[a-f0-9]{48}$/.test(nonce);
const limits = {
  "source-title": 300,
  "source-body": 12000,
  topic: 120,
  facts: 6000,
  title: 300,
  body: 12000,
  prompt: 16000,
  headline: 300,
  caption: 600,
  angle: 12,
  layout: 12,
  theme: 12,
};
const metricNames = { likes: "点赞", saves: "收藏", comments: "评论" };
const initial = () => ({
  version: 1,
  fields: { angle: "auto", layout: "auto", theme: "dawn" },
  notes: [],
  tasks: [],
});
let notes = [],
  tasks = [],
  backup = null,
  lastTitle = "",
  timer,
  revision = 0,
  edited = false;
const text = (tag, value, cls = "") => {
  const el = document.createElement(tag);
  el.textContent = value;
  el.className = cls;
  return el;
};
function say(message, warn = false) {
  const box = $("notice");
  box.hidden = !message;
  box.className = warn ? "warn" : "";
  box.textContent = message;
  clearTimeout(timer);
  timer = setTimeout(() => (box.hidden = true), 6000);
}
function action(id, run) {
  $(id).addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      await run();
    } catch (err) {
      say(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });
}
function button(label, run, cls = "") {
  const btn = text("button", label, cls);
  btn.onclick = run;
  return btn;
}
function bullets(parent, items) {
  if (!items?.length) return;
  const list = document.createElement("ul");
  for (const item of items) list.append(text("li", item));
  parent.append(list);
}
function resetCover() {
  $("poster").removeAttribute("src");
  $("poster").hidden = true;
  $("illustration").hidden = true;
  $("illustration").getContext("2d").clearRect(0, 0, 900, 1200);
  $("poster-empty").hidden = false;
  $("download").disabled = true;
  $("detail").textContent = "";
}
function mark() {
  edited = true;
  revision++;
  $("checks").hidden = true;
  $("length").textContent = Array.from(val("body")).length + " 字";
  if (lastTitle !== val("title")) {
    if (!val("headline") || val("headline") === lastTitle) {
      $("headline").value = val("title");
      resetCover();
    }
    lastTitle = val("title");
    highlightTitle();
  }
}
function highlightTitle() {
  for (const option of $("titles").children)
    option.setAttribute("aria-pressed", String(option.textContent === val("title")));
}
function clearIdeas() {
  $("titles").replaceChildren();
  $("outline").textContent = "生成初稿后，在这里查看参考结构和写作提醒。";
}
function blankReport() {
  $("report").textContent = "点击「分析素材」计算本组笔记的表现。";
}
function show(page) {
  const guides = {
    write: backup
      ? "虚构示例 · 用桌面理线的三个要点试写笔记。可以换个标题，再点「设计封面」。"
      : localStudio
        ? "写下主题和要点，生成可编辑的初稿，再为笔记做一张封面。"
        : "点击「体验虚构示例」看样稿，或直接写下标题和正文。",
    library: "选择参考，补充互动数据，在样本之间比较表现。",
    cover: "试试不同的配色和标题位置，下载 900 × 1200 像素的竖版封面。",
    queue: "安排发布时间，随时载入旧稿继续修改。",
  };
  $("guide").textContent = guides[page];
  pageButtons.forEach((btn) => {
    const id = btn.dataset.page;
    $(id).hidden = id !== page;
    if (id === page) {
      btn.setAttribute("aria-current", "page");
      $("page-title").textContent = btn.textContent;
    } else btn.removeAttribute("aria-current");
  });
  if (page === "library") drawNotes();
  if (page === "queue") drawTasks();
  if (page === "cover" && $("poster").hidden) refreshCover();
  window.scrollTo(0, 0);
}
pageButtons.forEach((btn) => (btn.onclick = () => show(btn.dataset.page)));
if (!localStudio) {
  $("offline").hidden = false;
  for (const id of ["draft", "stats", "review"]) {
    $(id).disabled = true;
    $(id).textContent += "（需 Python）";
  }
  $("angle").disabled = $("photo").disabled = true;
  show("write");
}
Object.keys(limits).forEach((id) =>
  $(id).addEventListener("input", () => {
    mark();
    if (["layout", "caption", "headline", "theme"].includes(id)) refreshCover();
    if (["source-title", "source-body", "topic", "angle", "facts"].includes(id))
      clearIdeas();
  }),
);
window.addEventListener("beforeunload", (event) => {
  if (edited || backup?.unsaved) {
    event.preventDefault();
    event.returnValue = true;
  }
});
async function calculate(path, data) {
  if (!localStudio) throw Error("请先启动 Python 本机程序。");
  const before = revision;
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Studio": nonce },
      body: JSON.stringify(data),
      redirect: "error",
    });
  } catch {
    throw Error(
      "本机程序未连接。请运行 studio.py，再从启动窗口给出的地址打开。",
    );
  }
  const out = await response.json();
  if (!response.ok) throw Error(out.error || "请检查输入内容。");
  if (before !== revision) throw Error("输入已更改，请重新操作。");
  return out;
}
const source = () => ({ title: val("source-title"), body: val("source-body") });
const draft = () => ({ title: val("title"), body: val("body") });
const full = () => [val("title"), val("body")].filter(Boolean).join("\n\n");
function setDraft(note) {
  $("title").value = note.title;
  $("body").value = note.body;
  mark();
}
function setSource(note) {
  $("source-title").value = note.title;
  $("source-body").value = note.body;
  $("reference").open = true;
  clearIdeas();
  mark();
}
const same = (a, b) => a.title === b.title && a.body === b.body;
action("clear-source", () => setSource({ title: "", body: "" }));
action("pick", () => show("library"));
action("library-back", () => show("write"));
action("queue-back", () => show("write"));
action("cover-back", () => show("write"));
action("add", () => {
  const n = source();
  if (!n.title && !n.body) throw Error("请先添加参考标题或正文。");
  if (notes.some((x) => same(n, x))) throw Error("这篇笔记已经在素材库里了。");
  capacity([...notes, n]);
  notes.push({ ...n, likes: null, saves: null, comments: null });
  mark();
  blankReport();
  say("已收入素材库。可以在「素材分析」补充互动数据。");
});
function capacity(rows) {
  if (
    rows.length > 50 ||
    rows.reduce((n, row) => n + row.body.length, 0) > 120000
  )
    throw Error(
      "素材最多 50 篇，正文合计不超过 12 万字。复查时也计入当前参考。",
    );
}
function drawNotes() {
  const list = $("notes");
  list.replaceChildren();
  if (!notes.length)
    list.append(
      text(
        "p",
        "还没有素材。回到创作页，粘贴参考正文后点「收入素材库」。",
        "help",
      ),
    );
  notes.forEach((note, i) => {
    const item = text("div", "", "entry"),
      metrics = text("div", "", "metrics");
    item.append(
      text("h3", i + 1 + ". " + (note.title || "无标题")),
      text("p", note.body),
    );
    for (const [key, name] of Object.entries(metricNames)) {
      const label = text("label", name);
      const input = document.createElement("input");
      input.inputMode = "numeric";
      input.placeholder = "未知";
      input.value = note[key] ?? "";
      input.oninput = () => {
        if (
          !/^\d*$/.test(input.value) ||
          !Number.isSafeInteger(Number(input.value))
        ) {
          input.value = note[key] ?? "";
          say("请输入非负整数或留空。", true);
          return;
        }
        note[key] = input.value === "" ? null : Number(input.value);
        mark();
        blankReport();
      };
      label.append(input);
      metrics.append(label);
    }
    const row = text("div", "", "row end");
    row.append(
      button(
        "移除",
        () => {
          if (!confirm("从素材库移除这篇笔记？")) return;
          notes.splice(i, 1);
          mark();
          blankReport();
          drawNotes();
        },
        "link",
      ),
      button("用作参考", () => {
        setSource(note);
        show("write");
      }),
    );
    item.append(metrics, row);
    list.append(item);
  });
}
action("stats", async () => {
  if (!notes.length) throw Error("请先添加参考笔记。");
  const r = await calculate("/review", { notes });
  const box = $("report");
  box.replaceChildren(
    text(
      "strong",
      r.count +
        " 篇 · 平均正文 " +
        (r.avg_length ?? "—") +
        " 字 · 点赞中位数 " +
        (r.median_likes ?? "—"),
    ),
  );
  box.append(
    text("p", "高频词　" + (r.keywords.slice(0, 10).join(" / ") || "—")),
    text(
      "p",
      "按样本内百分位排序，点赞与收藏各占 40%，评论占 20%。缺失项不计分。",
      "help",
    ),
  );
  bullets(
    box,
    r.ranking.map(
      (item) =>
        (notes[item.index].title || "笔记 " + (item.index + 1)) +
        "　" +
        (item.score ?? "暂无分数") +
        " · " +
        item.reason,
    ),
  );
});
async function generateDraft() {
  if (!val("topic")) throw Error("请先填写新主题。");
  if (full() && !confirm("用新初稿替换当前标题和正文？可以先存入清单。"))
    return;
  const r = await calculate("/draft", {
    ...source(),
    topic: val("topic"),
    facts: val("facts"),
    angle: val("angle"),
  });
  displayDraft(r);
  return true;
}
function displayDraft(r) {
  if (r.body.length > limits.body) throw Error("初稿过长，请减少要点。");
  setDraft({ title: r.titles[0], body: r.body });
  $("prompt").value = r.prompt;
  $("titles").replaceChildren(
    ...r.titles.map((t) =>
      button(t, () => {
        $("title").value = t;
        mark();
      }),
    ),
  );
  highlightTitle();
  $("outline").replaceChildren();
  bullets($("outline"), [...r.outline, ...r.warnings]);
  if (window.innerWidth <= 900) $("title").closest("article").scrollIntoView();
}
action("draft", async () => {
  if (await generateDraft())
    say("已生成本地初稿。点击候选标题可替换，发布前请逐条核实。");
});
action("review", async () => {
  if (!full()) throw Error("请先写一篇草稿。");
  const refs = notes.slice(),
    n = source();
  if ((n.title || n.body) && !refs.some((x) => same(x, n))) refs.push(n);
  capacity(refs);
  const r = await calculate("/review", {
    ...draft(),
    facts: val("facts"),
    notes: refs,
  });
  const box = $("checks");
  box.hidden = false;
  box.replaceChildren(
    text(
      "strong",
      "最高相似度 " +
        (r.similarity == null ? "—" : r.similarity + "%") +
        "　文风评分 " +
        (r.style ?? "—"),
    ),
  );
  if (r.closest_index != null)
    box.append(
      text(
        "p",
        "最接近的参考　" +
          (refs[r.closest_index].title ||
            "第 " + (r.closest_index + 1) + " 篇"),
      ),
    );
  else box.append(text("p", "加入参考文本后可以比较相似度。"));
  if (r.matches.length)
    box.append(text("p", "重合片段　" + r.matches.join(" / ")));
  bullets(box, [...r.warnings, ...r.tips]);
  box.append(
    text(
      "p",
      "仅与当前参考和素材库比较。分数供编辑参考，无法证明原创性。",
      "help",
    ),
  );
  box.scrollIntoView({ block: "nearest" });
});
function saveFile(value, name, type) {
  const a = document.createElement("a"),
    link = URL.createObjectURL(new Blob([value], { type }));
  a.href = link;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(link), 2000);
}
async function copy(value) {
  if (!value) throw Error("目前没有可复制的内容。");
  try {
    await navigator.clipboard.writeText(value);
    say("已复制。");
  } catch {
    throw Error("浏览器未允许复制。请选中文字后手动复制。");
  }
}
action("copy", () => copy(full()));
action("copy-prompt", () => {
  if (
    val("prompt") &&
    confirm("将复制提示词框现有内容。请确认它与本次主题一致，且不含私人资料。")
  )
    return copy(val("prompt"));
  $("prompt").parentElement.open = true;
});
action("txt", () => {
  if (!full()) throw Error("请先写一篇草稿。");
  saveFile(full(), "note.txt", "text/plain;charset=utf-8");
});
// Built-in covers use the browser's local fonts. Photo composition stays in Python.
const palettes = {
  dawn: {
    paper: "#fff5e4", ink: "#372826", sky: "#f7aa75", light: "#ffe6a7",
    sun: "#fff8da", far: "#e38460", ridge: "#a04f49", lake: "#ffb883", shore: "#443038",
  },
  pine: {
    paper: "#edf3e8", ink: "#163d39", sky: "#77b6ac", light: "#ffeba9",
    sun: "#fffbd8", far: "#78a98d", ridge: "#347568", lake: "#a0d4bf", shore: "#184844",
  },
  night: {
    paper: "#17233d", ink: "#fff5d5", sky: "#1d3461", light: "#d68b89",
    sun: "#ffe5ac", far: "#7e6681", ridge: "#344475", lake: "#536fa2", shore: "#111c3e",
  },
};

function coverLines(ctx, value, bold) {
  let rows, size;
  const characters = Array.from(value.replace(/\s+/g, " "));
  for (size = bold ? 86 : 40; ; size -= 2) {
    ctx.font = (bold ? "700 " : "400 ") + size +
      'px "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif';
    rows = [""];
    for (const c of characters) {
      const line = rows.length - 1;
      if (ctx.measureText(rows[line] + c).width > 760) {
        let last = "";
        if ("，。、！？；：）》」".includes(c)) {
          const prev = Array.from(rows[line]);
          last = prev.pop();
          rows[line] = prev.join("");
        }
        rows.push(last + c.trimStart());
        if (rows.length > 3) break;
      } else rows[line] += c;
    }
    if (size <= (bold ? 46 : 28) ||
        (rows.length <= 3 && (rows.length === 1 || ctx.measureText(rows.at(-1)).width >= size * 2)))
      break;
  }
  const shortened = rows.length > 3;
  if (shortened) {
    rows.length = 3;
    const last = Array.from(rows[2]);
    while (ctx.measureText(last.join("") + "…").width > 760) last.pop();
    rows[2] = last.join("").trimEnd() + "…";
  }
  if (!value) rows.length = 0;
  return { rows, shortened, font: ctx.font, step: Math.round(size * 1.33) };
}

function paintLake(ctx, p, top, height) {
  ctx.save();
  ctx.translate(64, top);
  ctx.beginPath();
  ctx.rect(0, 0, 772, height);
  ctx.clip();
  const horizon = height * 0.67;
  const sky = ctx.createLinearGradient(0, 0, 0, horizon);
  sky.addColorStop(0, p.sky);
  sky.addColorStop(1, p.light);
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 772, height);
  ctx.fillStyle = p.sun;
  ctx.beginPath();
  ctx.arc(495, height * 0.33, Math.min(114, height * 0.23), 0, Math.PI * 2);
  ctx.fill();
  for (let i = 0; i < 3; i++) {
    ctx.beginPath();
    ctx.moveTo(0, horizon);
    for (let x = 0; x <= 772; x += 2) {
      const wave = Math.cos(x / 129 + i * 1.4) + 0.22 * Math.cos(x / 41 + i);
      ctx.lineTo(x, height * (0.44 + i * 0.1 - wave * 0.14));
    }
    ctx.lineTo(772, horizon);
    ctx.fillStyle = [p.far, p.ridge, p.shore][i];
    ctx.fill();
  }
  ctx.fillStyle = p.lake;
  ctx.fillRect(0, horizon, 772, height);
  ctx.fillStyle = p.sun;
  for (let i = 0; i < 16; i++) {
    const w = (16 - i) * (8 + 2 * Math.cos(i * 7));
    ctx.fillRect(495 - w / 2 + 20 * Math.sin(i * 5), horizon + height * 0.019 * i, w, 4);
  }
  ctx.fillStyle = p.shore;
  ctx.beginPath();
  ctx.moveTo(0, height * 0.74);
  ctx.bezierCurveTo(155, height * 0.77, 200, height * 0.98, 620, height);
  ctx.lineTo(0, height);
  ctx.fill();
  ctx.restore();
}

function refreshCover() {
  resetCover();
  const photo = !!$("photo").files.length;
  $("theme-options").hidden = photo;
  $("render").hidden = $("forget-photo").hidden = !photo;
  $("poster-empty").textContent = photo
    ? "点「生成照片封面」预览"
    : "输入标题，预览封面";
  if (photo || !val("headline")) return;
  const canvas = $("illustration"), ctx = canvas.getContext("2d");
  const p = palettes[val("theme")], layout = val("layout");
  const title = coverLines(ctx, val("headline"), true);
  const caption = coverLines(ctx, val("caption"), false);
  const textH = 38 + title.rows.length * title.step +
    (caption.rows.length ? 15 + caption.rows.length * caption.step : 0);
  ctx.fillStyle = p.paper;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  let y = layout === "bottom" ? 1136 - textH : 64;
  if (layout === "minimal") y = (1200 - textH) / 2;
  else paintLake(ctx, p, layout === "bottom" ? 64 : y + textH + 40, 1032 - textH);
  ctx.fillStyle = p === palettes.night ? p.sun : p.ridge;
  ctx.fillRect(64, y, 95, 9);
  y += 38;
  ctx.fillStyle = p.ink;
  ctx.textBaseline = "middle";
  for (const block of [title, caption]) {
    ctx.font = block.font;
    for (const line of block.rows) {
      ctx.fillText(line, 64, y + block.step / 2);
      y += block.step;
    }
    y += 15;
  }
  $("poster-empty").hidden = true;
  canvas.hidden = false;
  $("download").disabled = false;
  $("detail").textContent = title.shortened || caption.shortened
    ? "封面文字过长，已截短。请检查预览或精简文字。"
    : "实时预览 · 900 × 1200 PNG";
}

action("to-cover", () => {
  if (!val("headline") && val("title")) {
    $("headline").value = val("title");
    mark();
  }
  show("cover");
  if (window.innerWidth <= 900 && !$("download").disabled)
    $("download").closest("article").scrollIntoView();
});
action("use-title", () => {
  if (!val("title")) throw Error("请先在笔记创作页填写标题。");
  $("headline").value = val("title");
  mark();
  refreshCover();
});
$("photo").onchange = () => {
  revision++;
  refreshCover();
};
action("forget-photo", () => {
  $("photo").value = "";
  revision++;
  refreshCover();
});
action("render", async () => {
  if (!val("headline")) throw Error("请填写封面标题。");
  const photo = $("photo").files[0],
    before = revision;
  if (photo && photo.size > 8 * 1024 * 1024)
    throw Error("请选择 8 MB 以内的图片。");
  let encoded = "";
  if (photo)
    encoded = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(Error("无法读取该图片。"));
      reader.readAsDataURL(photo);
    });
  if (before !== revision) return;
  say("正在本机排版…");
  const r = await calculate("/cover", {
    title: val("headline"),
    caption: val("caption"),
    layout: val("layout"),
    photo: encoded,
  });
  $("poster").src = "data:image/png;base64," + r.png;
  $("poster").hidden = false;
  $("poster-empty").hidden = true;
  $("detail").textContent = r.detail;
  $("download").disabled = false;
  say("封面已生成。");
});
action("download", () => {
  if (!$("illustration").hidden) {
    $("illustration").toBlob((file) => {
      if (file) saveFile(file, "cover.png", "image/png");
      else say("未能导出封面，请更换浏览器后重试。", true);
    }, "image/png");
    return;
  }
  const content = $("poster").src.split(",")[1];
  if (!content) throw Error("请先生成封面。");
  const bytes = Uint8Array.from(atob(content), (c) => c.charCodeAt(0));
  saveFile(bytes, "cover.png", "image/png");
});

function drawTasks() {
  const box = $("tasks");
  box.replaceChildren();
  if (!tasks.length)
    box.append(
      text("p", "还没有笔记。在创作页点「存入清单」添加第一篇。", "help"),
    );
  tasks.forEach((task, i) => {
    const item = text("div", "", "entry"),
      row = text("div", "", "row end");
    item.append(
      text(
        "h3",
        (task.done ? "已发布　" : "待发布　") + (task.title || "无标题"),
      ),
      text("p", task.body),
    );
    const schedule = document.createElement("input");
    schedule.type = "datetime-local";
    schedule.value = task.date;
    schedule.setAttribute("aria-label", "本地计划时间");
    schedule.onchange = () => {
      task.date = schedule.value;
      mark();
    };
    row.append(
      schedule,
      button("载入草稿", () => {
        if (full() && !confirm("替换当前草稿？")) return;
        setDraft(task);
        clearIdeas();
        $("prompt").value = "";
        show("write");
      }),
      button(
        task.done ? "改回待发布" : "已手动发布",
        () => {
          task.done = !task.done;
          mark();
          drawTasks();
        },
        "dark",
      ),
      button(
        "移除",
        () => {
          if (confirm("移除这条记录？")) {
            tasks.splice(i, 1);
            mark();
            drawTasks();
          }
        },
        "link",
      ),
    );
    item.append(row);
    box.append(item);
  });
}
action("to-queue", () => {
  if (!full()) throw Error("请先写一篇草稿。");
  if (tasks.length >= 50)
    throw Error("清单限 50 篇。请先导出备份并移除部分记录。");
  tasks.unshift({ ...draft(), date: "", done: false });
  mark();
  show("queue");
});
function snapshot() {
  return {
    version: 1,
    fields: Object.fromEntries(
      Object.keys(limits).map((id) => [id, $(id).value]),
    ),
    notes,
    tasks,
  };
}
function validate(raw) {
  const bad = () => {
    throw Error("无法导入，请选用本程序导出的完整工作区文件。");
  };
  const str = (s, max) => {
    if (typeof s !== "string" || s.length > max) bad();
    return s;
  };
  if (
    !raw ||
    raw.version !== 1 ||
    !raw.fields ||
    !Array.isArray(raw.notes) ||
    !Array.isArray(raw.tasks) ||
    raw.tasks.length > 50 ||
    raw.notes.length > 50
  )
    bad();
  const out = initial();
  for (const [id, limit] of Object.entries(limits)) {
    // Preserve backups exported before the illustration palette was added.
    if (id === "theme" && raw.fields.theme === undefined) continue;
    out.fields[id] = str(raw.fields[id], limit);
  }
  for (const id of ["angle", "layout", "theme"])
    if (![...$(id).options].some((o) => o.value === out.fields[id])) bad();
  function content(n) {
    if (!n || typeof n !== "object") bad();
    return { title: str(n.title, 300), body: str(n.body, 12000) };
  }
  out.notes = raw.notes.map((n) => {
    const result = content(n);
    for (const key of Object.keys(metricNames)) {
      if (n[key] !== null && (!Number.isSafeInteger(n[key]) || n[key] < 0))
        bad();
      result[key] = n[key];
    }
    return result;
  });
  capacity(out.notes);
  out.tasks = raw.tasks.map((t) => {
    const result = content(t);
    if (typeof t.done !== "boolean" || typeof t.date !== "string") bad();
    const date = document.createElement("input");
    date.type = "datetime-local";
    date.value = t.date;
    if (date.value !== t.date) bad();
    return { ...result, done: t.done, date: t.date };
  });
  return out;
}
function applyWorkspace(data, dirty = false) {
  for (const id of Object.keys(limits)) $(id).value = data.fields[id] ?? "";
  lastTitle = val("title");
  $("reference").open = Boolean(val("source-title") || val("source-body"));
  notes = data.notes;
  tasks = data.tasks;
  $("photo").value = "";
  resetCover();
  clearIdeas();
  blankReport();
  $("notes").replaceChildren();
  $("tasks").replaceChildren();
  $("checks").replaceChildren();
  mark();
  edited = dirty;
  show("write");
}
action("save", () => {
  const workspace = validate(snapshot());
  saveFile(
    JSON.stringify(workspace, null, 2),
    backup ? "sample-workspace.json" : "note-workspace.json",
    "application/json",
  );
  say("已请求下载。请确认文件已保存到私人位置，图片需另存。");
  edited = false;
});
action("load", () => {
  if (backup) throw Error("请先退出示例再导入个人工作区。");
  $("restore").click();
});
$("restore").onchange = async () => {
  const file = $("restore").files[0];
  $("restore").value = "";
  if (!file || backup) return;
  const before = revision;
  try {
    if (file.size > 8 * 1024 * 1024) throw Error("工作区文件不能超过 8 MB。");
    const data = validate(JSON.parse(await file.text()));
    if (before !== revision || backup)
      throw Error("工作区已发生变化。请重新导入。");
    if (
      confirm("用已检查的备份替换当前工作区？未导出的内容和图片预览将丢失。")
    ) {
      applyWorkspace(data);
      say("已导入本地工作区。");
    }
  } catch (e) {
    say(
      e instanceof SyntaxError ? "文件无法解析，工作区保持不变。" : e.message,
      true,
    );
  }
};
action("demo", async () => {
  if (backup) {
    if (
      (edited || $("photo").files.length || !$("poster").hidden) &&
      !confirm("退出示例会丢弃本次修改和图片预览，是否继续？")
    )
      return;
    const old = backup;
    backup = null;
    applyWorkspace(old.data, old.unsaved);
    $("demo").textContent = "体验虚构示例";
    $("demo").setAttribute("aria-pressed", "false");
    say("已返回你的工作区。");
    return;
  }
  if (
    ($("photo").files.length || !$("poster").hidden) &&
    !confirm("进入示例会清除本次图片和预览。要继续吗？")
  )
    return;
  backup = { data: snapshot(), unsaved: edited };
  const sample = initial();
  sample.notes = [
    {
      title: "窄窗台怎么放绿植？",
      body:
        "窗台太窄，怎样浇水才不用搬开花盆？" +
        "\n\n先量可用宽度，再按需要的光照分组。\n最后把经常浇水的那组放在外侧。\n\n你会留多少空位？",
      likes: 36,
      saves: 27,
      comments: 6,
    },
    {
      title: "整理小书架的两个步骤",
      body: "先分出常读的几本，再把其余书按高度放回去。",
      likes: 24,
      saves: 17,
      comments: 8,
    },
    {
      title: "窄桌面的收纳观察",
      body: "把桌面物件按使用频率分组，常用的留在手边。",
      likes: 18,
      saves: null,
      comments: 3,
    },
  ];
  Object.assign(sample.fields, {
    "source-title": sample.notes[0].title,
    "source-body": sample.notes[0].body,
    topic: "桌面理线",
    caption: "选好线夹，贴上标签，留足活动空间",
    facts:
      "量好桌沿厚度，再选线夹\n用纸签标记线缆两端\n给经常移动的充电线留一段余量",
  });
  applyWorkspace(sample);
  $("demo").textContent = "退出示例";
  $("demo").setAttribute("aria-pressed", "true");
  if (localStudio) {
    await generateDraft();
  } else {
    // A fixed, editable example for visitors without Python. No user input is
    // used to generate this snapshot. The browser test checks it against /draft.
    displayDraft({
      titles: [
        "桌面理线的 3 个要点", "桌面理线的实用清单", "桌面理线，先看细节",
        "桌面理线的简明指南", "桌面理线，聊点具体的",
      ],
      body: [
        "桌面理线，从哪儿开始？",
        "01、量好桌沿厚度，再选线夹。",
        "02、用纸签标记线缆两端。",
        "03、给经常移动的充电线留一段余量。",
        "你最想多了解哪一步？",
      ].join("\n\n"),
      outline: ["预置样稿 · 开头提问，正文按步骤分段，最后邀请读者讨论。"],
      prompt: "",
      warnings: ["生成个人初稿和配套提示词需要启动 Python 本机程序。"],
    });
  }
  edited = false;
});

// Keep public demos separate from local files and the Python workspace.
if (!localStudio && location.protocol.startsWith("http")) {
  $("demo-strip").hidden = false;
  $("load").hidden = $("save").hidden = $("demo").hidden = true;
  $("restore").disabled = true;
  $("offline").textContent = "静态预览 · 换一个标题，点「设计封面」试试三款插画。生成新稿、分析或使用照片请下载并启动本机版。";
  document.querySelector(".badge").textContent = "虚构样稿 · 刷新重置";
  $("demo").click();
}
