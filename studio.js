"use strict";
const $ = (id) => document.getElementById(id);
const val = (id) => $(id).value.trim();
const pageButtons = [...document.querySelectorAll("nav [data-page]")];
const nonce = document.querySelector('meta[name="studio"]').content;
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
};
const metricNames = { likes: "点赞", saves: "收藏", comments: "评论" };
const initial = () => ({
  version: 1,
  fields: { angle: "auto", layout: "auto" },
  notes: [],
  tasks: [],
});
let notes = [],
  tasks = [],
  backup = null,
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
  $("poster-empty").hidden = false;
  $("download").disabled = true;
  $("detail").textContent = "";
}
function mark() {
  edited = true;
  revision++;
  $("checks").hidden = true;
  $("length").textContent = Array.from(val("body")).length + " 字";
}
function clearIdeas() {
  $("titles").replaceChildren();
  $("outline").textContent = "生成初稿后，在这里查看参考结构和写作提醒。";
}
function blankReport() {
  $("report").textContent = "点击「分析素材」计算本组笔记的表现。";
}
function show(page) {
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
  window.scrollTo(0, 0);
}
pageButtons.forEach((btn) => (btn.onclick = () => show(btn.dataset.page)));
$("offline").hidden = location.protocol !== "file:";
Object.keys(limits).forEach((id) =>
  $(id).addEventListener("input", () => {
    mark();
    if (["layout", "caption", "headline"].includes(id)) resetCover();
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
  clearIdeas();
  mark();
}
const same = (a, b) => a.title === b.title && a.body === b.body;
action("clear-source", () => setSource({ title: "", body: "" }));
action("pick", () => show("library"));
action("library-back", () => show("write"));
action("queue-back", () => show("write"));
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
action("draft", async () => {
  if (!val("topic")) throw Error("请先填写新主题。");
  if (full() && !confirm("用新初稿替换当前标题和正文？可以先存入清单。"))
    return;
  const r = await calculate("/draft", {
    ...source(),
    topic: val("topic"),
    facts: val("facts"),
    angle: val("angle"),
  });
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
  $("outline").replaceChildren();
  bullets($("outline"), [...r.outline, ...r.warnings]);
  say("已生成本地初稿。点击候选标题可替换，发布前请逐条核实。");
  if (window.innerWidth < 900) $("title").scrollIntoView({ block: "center" });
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
action("to-cover", () => {
  if (!$("headline").value) $("headline").value = val("title");
  show("cover");
});
action("use-title", () => {
  $("headline").value = val("title");
  resetCover();
  mark();
});
$("photo").onchange = () => {
  revision++;
  resetCover();
};
action("forget-photo", () => {
  $("photo").value = "";
  revision++;
  resetCover();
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
  for (const [id, limit] of Object.entries(limits))
    out.fields[id] = str(raw.fields[id], limit);
  for (const id of ["angle", "layout"])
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
action("demo", () => {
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
        "窗台太窄，浇水时总得搬开花盆。" +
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
    facts:
      "量好桌沿厚度，再选线夹\n用纸签标记线缆两端\n给经常移动的充电线留一段余量",
  });
  applyWorkspace(sample);
  $("demo").textContent = "退出示例";
  say("这些是虚构示例。点「生成初稿」开始体验。");
});
