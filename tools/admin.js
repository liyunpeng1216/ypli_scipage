/* 本地内容编辑器：表单由 schema 生成，保存后由本地服务器重新生成页面 */
(function () {
  "use strict";

  var state = null;
  var currentTab = "site";
  var dirty = false;

  var tabsEl = document.getElementById("tabs");
  var titleEl = document.getElementById("page-title");
  var descEl = document.getElementById("page-desc");
  var editorEl = document.getElementById("editor");
  var statusEl = document.getElementById("status");
  var logEl = document.getElementById("log");
  var saveBtn = document.getElementById("save-btn");
  var reloadBtn = document.getElementById("reload-btn");
  var syncBtn = document.getElementById("sync-btn");

  var TABS = [
    {
      id: "site",
      label: "站点设置",
      title: "站点设置",
      desc: "站点名称、个人信息、邮箱、招生年份与学术链接。",
      items: [
        {
          type: "note",
          html: "这里的内容会写入所有页面的页头、页脚和公共区块。导航栏目顺序与名称在页面模板中固定。"
        },
        { type: "field", path: "site.name", label: "站点名称 / 姓名", input: "text" },
        { type: "field", path: "site.tagline", label: "副标题", input: "text" },
        { type: "field", path: "site.piName", label: "姓名", input: "text" },
        { type: "field", path: "site.piRole", label: "头衔", input: "text" },
        { type: "field", path: "site.email", label: "联系邮箱", input: "text", hint: "会同步到页脚、招生和联系页面" },
        { type: "field", path: "site.admissionYear", label: "招生年份", input: "text", hint: "例如 2027" },
        { type: "field", path: "site.admissionLabel", label: "招生状态", input: "text", hint: "例如 硕士 / 博士招生中" },
        { type: "field", path: "site.admissionBadge", label: "招生徽章文字", input: "text" },
        { type: "field", path: "site.sealAlt", label: "院徽替代文字", input: "text", hint: "用于无障碍阅读，不会显示在页面上" },
        { type: "field", path: "site.domain", label: "网站域名", input: "text", hint: "如 https://lab.example.edu.cn；用于 canonical 与分享链接，可留空" },
        { type: "field", path: "profileLinks.googleScholar", label: "Google Scholar 链接", input: "text" },
        { type: "field", path: "profileLinks.orcid", label: "ORCID 链接", input: "text" },
        { type: "field", path: "profileLinks.researchgate", label: "ResearchGate 链接", input: "text" },
        { type: "field", path: "profileLinks.webOfScience", label: "Web of Science 链接", input: "text" },
      ]
    },
    {
      id: "home",
      label: "首页",
      title: "首页",
      desc: "首页 Banner、个人简介和招生提示。研究方向卡片会自动取自“研究方向”。",
      items: [
        {
          type: "note",
          html: "首页的研究方向卡片取自“研究方向”的前四项；无需重复填写。"
        },
        { type: "field", path: "home.bannerKicker", label: "Banner 小字", input: "text" },
        { type: "field", path: "home.bannerTitle", label: "Banner 主标题", input: "textarea", rows: 3, hint: "可使用换行，页面会分成两行显示" },
        { type: "field", path: "home.bannerLead", label: "Banner 说明", input: "textarea", rows: 3 },
        { type: "field", path: "home.bio", label: "首页个人简介", input: "textarea", rows: 5 },
        { type: "field", path: "home.admissionsText", label: "首页招生提示", input: "textarea", rows: 3 }
      ]
    },
    {
      id: "research",
      label: "研究方向",
      title: "研究方向",
      desc: "四个研究方向、研究路径、研究平台和页尾提示。",
      items: [
        { type: "field", path: "research.lead", label: "页面导语", input: "textarea", rows: 3 },
        {
          type: "list",
          list: "research.directions",
          label: "研究方向",
          desc: "首页显示每项的前两句 short，研究方向页显示 long。",
          itemLabel: "方向",
          itemFields: [
            { key: "title", label: "标题", input: "text" },
            { key: "short", label: "首页简介", input: "textarea", rows: 2 },
            { key: "long", label: "研究方向页正文", input: "textarea", rows: 4 },
            { key: "tags", label: "关键词", input: "text", hint: "用逗号分隔" }
          ]
        },
        {
          type: "list",
          list: "research.flow",
          label: "研究路径",
          desc: "从结构设计、样品制备到结构表征与性能验证的步骤。",
          itemLabel: "步骤",
          itemFields: [
            { key: "title", label: "标题", input: "text" },
            { key: "desc", label: "说明", input: "text" }
          ]
        },
        {
          type: "list",
          list: "research.platforms",
          label: "研究平台",
          desc: "个人的实验与结构表征平台。",
          itemLabel: "平台",
          itemFields: [
            { key: "title", label: "名称", input: "text" },
            { key: "desc", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        { type: "field", path: "research.notice", label: "页尾提示", input: "textarea", rows: 2, hint: "可用 {{publicationsLink}}、{{admissionsLink}}" }
      ]
    },
    {
      id: "publications",
      label: "成果及论文",
      title: "成果及论文",
      desc: "科研项目、基金、专利、获奖与论文。空列表对应的栏目不会显示在页面上。",
      items: [
        {
          type: "note",
          html: "项目、基金、专利、获奖等列表为空时，页面会自动隐藏该栏目；有了数据再添加即可。论文列表来自 <code>data/publications.json</code>，在右上角“同步论文”更新。"
        },
        { type: "field", path: "achievements.projectsTitle", label: "科研项目栏目名", input: "text" },
        { type: "field", path: "achievements.fundingTitle", label: "科研基金栏目名", input: "text" },
        { type: "field", path: "achievements.patentsTitle", label: "专利栏目名", input: "text" },
        { type: "field", path: "achievements.awardsTitle", label: "获奖栏目名", input: "text" },
        { type: "field", path: "achievements.othersTitle", label: "其他成果栏目名", input: "text" },
        {
          type: "list",
          list: "achievements.projects",
          label: "科研项目",
          desc: "主持或参与的研究项目。",
          itemFields: [
            { key: "title", label: "项目名称", input: "text" },
            { key: "source", label: "来源", input: "text", hint: "如 国家自然科学基金委员会" },
            { key: "number", label: "项目编号", input: "text" },
            { key: "role", label: "角色", input: "text", hint: "如 主持 / 参与" },
            { key: "period", label: "起止时间", input: "text", hint: "如 2025–2028" },
            { key: "amount", label: "经费", input: "text", hint: "可留空" }
          ]
        },
        {
          type: "list",
          list: "achievements.funding",
          label: "科研基金",
          desc: "人才基金、开放基金、横向课题等。",
          itemFields: [
            { key: "title", label: "基金名称", input: "text" },
            { key: "source", label: "来源", input: "text" },
            { key: "number", label: "编号", input: "text" },
            { key: "role", label: "角色", input: "text" },
            { key: "period", label: "起止时间", input: "text" },
            { key: "amount", label: "经费", input: "text", hint: "可留空" }
          ]
        },
        {
          type: "list",
          list: "achievements.patents",
          label: "专利",
          desc: "发明专利、实用新型等；没有就保持为空，页面不会显示。",
          itemFields: [
            { key: "title", label: "专利名称", input: "text" },
            { key: "number", label: "申请号 / 授权号", input: "text" },
            { key: "inventors", label: "发明人", input: "text" },
            { key: "status", label: "状态", input: "text", hint: "如 已授权 / 申请中" },
            { key: "date", label: "日期", input: "text" }
          ]
        },
        {
          type: "list",
          list: "achievements.awards",
          label: "获奖与荣誉",
          desc: "教学、科研或人才类奖励。",
          itemFields: [
            { key: "title", label: "奖项名称", input: "text" },
            { key: "issuer", label: "颁奖单位", input: "text" },
            { key: "year", label: "年份", input: "text" },
            { key: "level", label: "级别", input: "text", hint: "如 国家级 / 省级 / 校级" }
          ]
        },
        {
          type: "list",
          list: "achievements.others",
          label: "其他成果",
          desc: "学术兼职、专著、标准、鉴定成果等。",
          itemFields: [
            { key: "title", label: "名称", input: "text" },
            { key: "year", label: "年份", input: "text" },
            { key: "detail", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        { type: "field", path: "publications.metaLabel", label: "论文列表标题", input: "text" },
        { type: "field", path: "publications.note", label: "论文页尾说明", input: "textarea", rows: 3, hint: "可用 {{orcidLink}}、{{scholarLink}}" }
      ]
    },
    {
      id: "admissions",
      label: "招生信息",
      title: "招生信息",
      desc: "招生名额、申请步骤、导师看重的能力与常见问题。",
      items: [
        { type: "field", path: "admissions.bannerText", label: "招生横幅说明", input: "textarea", rows: 2 },
        { type: "field", path: "admissions.lead", label: "页面导语", input: "textarea", rows: 3 },
        {
          type: "list",
          list: "admissions.positions",
          label: "招生名额",
          desc: "博士、硕士、本科科研训练三类入口。",
          itemLabel: "招生类型",
          itemFields: [
            { key: "title", label: "类型", input: "text" },
            { key: "count", label: "名额", input: "text", hint: "例如 1–2 名" },
            { key: "desc", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        {
          type: "list",
          list: "admissions.steps",
          label: "申请步骤",
          desc: "申请卡片左侧的步骤。",
          itemLabel: "步骤",
          itemFields: [
            { key: "title", label: "标题", input: "text" },
            { key: "desc", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        { type: "field", path: "admissions.applyIntro", label: "申请卡片导语", input: "textarea", rows: 2 },
        { type: "field", path: "admissions.emailSubject", label: "邮件标题建议", input: "text", hint: "可用 {{year}}" },
        { type: "field", path: "admissions.replyNote", label: "回复说明", input: "text" },
        {
          type: "list",
          list: "admissions.qualities",
          label: "我们看重什么",
          desc: "招生页的四项特质。",
          itemLabel: "特质",
          itemFields: [
            { key: "title", label: "标题", input: "text" },
            { key: "desc", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        {
          type: "list",
          list: "admissions.faq",
          label: "常见问题",
          desc: "折叠问答。",
          itemLabel: "问答",
          itemFields: [
            { key: "question", label: "问题", input: "text" },
            { key: "answer", label: "回答", input: "textarea", rows: 3 }
          ]
        }
      ]
    },
    {
      id: "contact",
      label: "联系我们",
      title: "联系我们",
      desc: "联系方式、地图占位、学术档案与招生咨询说明。",
      items: [
        { type: "field", path: "contact.lead", label: "页面导语", input: "textarea", rows: 2 },
        {
          type: "list",
          list: "contact.rows",
          label: "联系信息",
          desc: "邮箱由“站点设置”自动生成，这里填写其他信息。",
          itemLabel: "信息行",
          itemFields: [
            { key: "label", label: "标签", input: "text" },
            { key: "value", label: "内容", input: "text" }
          ]
        },
        { type: "field", path: "contact.mapTitle", label: "地图卡片标题", input: "text" },
        { type: "field", path: "contact.mapSub", label: "地图卡片副标题", input: "text" },
        { type: "field", path: "contact.profileTitle", label: "学术档案标题", input: "text" },
        { type: "field", path: "contact.admissionTitle", label: "招生咨询标题", input: "text" },
        { type: "field", path: "contact.admissionParagraph1", label: "招生咨询 第一段", input: "textarea", rows: 3, hint: "可用 {{year}}、{{admissionsLink}}" },
        { type: "field", path: "contact.admissionParagraph2", label: "招生咨询 第二段", input: "textarea", rows: 3 }
      ]
    }
  ];

  function esc(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getPath(object, path) {
    return String(path).split(".").reduce(function (current, key) {
      return current && current[key] !== undefined ? current[key] : "";
    }, object);
  }

  function setPath(object, path, value) {
    var keys = String(path).split(".");
    var current = object;
    keys.forEach(function (key, index) {
      if (index === keys.length - 1) {
        current[key] = value;
        return;
      }
      if (!current[key] || typeof current[key] !== "object") current[key] = {};
      current = current[key];
    });
  }

  function listValue(path) {
    var value = getPath(state, path);
    return Array.isArray(value) ? value : [];
  }

  function fieldHtml(field, value, attrs, wide) {
    var isTextarea = field.input === "textarea";
    var cls = "admin-field" + (wide || isTextarea ? " wide" : "");
    var hint = field.hint ? '<em class="hint">' + esc(field.hint) + '</em>' : "";
    var input = "";
    if (isTextarea) {
      input = '<textarea rows="' + (field.rows || 3) + '" ' + attrs + '>' + esc(value) + '</textarea>';
    } else {
      input = '<input type="text" autocomplete="off" ' + attrs + ' value="' + esc(value) + '">';
    }
    return '<label class="' + cls + '"><span>' + esc(field.label) + hint + '</span>' + input + '</label>';
  }

  function renderScalar(field) {
    return fieldHtml(field, getPath(state, field.path), 'data-path="' + esc(field.path) + '"', false);
  }

  function renderList(item) {
    var list = listValue(item.list);
    var itemFields = item.itemFields || [];
    var cards = [];

    list.forEach(function (entry, index) {
      var fieldsHtml = itemFields.map(function (field) {
        var attrs = 'data-list="' + esc(item.list) + '" data-index="' + index + '" data-key="' + esc(field.key) + '"';
        return fieldHtml(field, entry ? entry[field.key] : "", attrs, false);
      }).join("");

      var upDisabled = index === 0 ? " disabled" : "";
      var downDisabled = index === list.length - 1 ? " disabled" : "";
      cards.push(
        '<div class="admin-item">' +
          '<div class="admin-item-top">' +
            '<span class="admin-item-index">' + String(index + 1).padStart(2, "0") + '</span>' +
            '<div class="admin-item-actions">' +
              '<button type="button" class="admin-icon-btn" data-action="up" data-list="' + esc(item.list) + '" data-index="' + index + '"' + upDisabled + ' title="上移">↑</button>' +
              '<button type="button" class="admin-icon-btn" data-action="down" data-list="' + esc(item.list) + '" data-index="' + index + '"' + downDisabled + ' title="下移">↓</button>' +
              '<button type="button" class="admin-icon-btn danger" data-action="remove" data-list="' + esc(item.list) + '" data-index="' + index + '" title="删除">删除</button>' +
            '</div>' +
          '</div>' +
          '<div class="admin-fields-grid">' + fieldsHtml + '</div>' +
        '</div>'
      );
    });

    if (!cards.length) {
      cards.push('<div class="admin-empty">还没有条目，点击“添加一项”开始填写。</div>');
    }

    return '<section class="admin-list">' +
      '<div class="admin-list-head">' +
        '<div><h2>' + esc(item.label || item.list) + '</h2>' +
        (item.desc ? '<p>' + esc(item.desc) + '</p>' : '') + '</div>' +
        '<button type="button" class="admin-add" data-action="add" data-list="' + esc(item.list) + '">＋ 添加一项</button>' +
      '</div>' +
      cards.join("") +
    '</section>';
  }

  function tabById(id) {
    return TABS.filter(function (tab) { return tab.id === id; })[0] || TABS[0];
  }

  function renderTabs() {
    tabsEl.innerHTML = TABS.map(function (tab) {
      return '<button type="button" data-tab="' + esc(tab.id) + '" class="' + (tab.id === currentTab ? "active" : "") + '">' + esc(tab.label) + '</button>';
    }).join("");
  }

  function renderTab() {
    var tab = tabById(currentTab);
    currentTab = tab.id;
    titleEl.textContent = tab.title;
    descEl.textContent = tab.desc;
    document.title = tab.title + "｜内容编辑";

    var html = [];
    var scalarBuffer = [];

    function flushScalars() {
      if (!scalarBuffer.length) return;
      html.push('<div class="admin-fields-grid">' + scalarBuffer.join("") + '</div>');
      scalarBuffer = [];
    }

    (tab.items || []).forEach(function (item) {
      if (item.type === "field") {
        scalarBuffer.push(renderScalar(item));
      } else if (item.type === "list") {
        flushScalars();
        html.push(renderList(item));
      } else if (item.type === "note") {
        flushScalars();
        html.push('<div class="admin-note">' + item.html + '</div>');
      }
    });
    flushScalars();

    editorEl.innerHTML = html.join("");
    renderTabs();
  }

  function markDirty() {
    dirty = true;
    if (statusEl.className.indexOf("is-success") !== -1) {
      setStatus("有未保存的修改。", "working");
    }
  }

  function setStatus(message, type) {
    statusEl.textContent = message || "";
    statusEl.className = "admin-status" + (type ? " is-" + type : "");
  }

  function showLog(text) {
    if (!text) {
      logEl.hidden = true;
      logEl.textContent = "";
      return;
    }
    logEl.hidden = false;
    logEl.textContent = text;
  }

  function setBusy(busy) {
    saveBtn.disabled = busy;
    syncBtn.disabled = busy;
    reloadBtn.disabled = busy;
  }

  function loadContent() {
    setBusy(true);
    setStatus("正在读取内容…", "working");
    fetch("/__content", { cache: "no-store" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (data) {
        state = data;
        dirty = false;
        renderTabs();
        renderTab();
        setBusy(false);
        setStatus("内容已载入。", "success");
        showLog("");
      })
      .catch(function (error) {
        setBusy(false);
        editorEl.innerHTML = '<div class="admin-loading is-error">无法读取内容文件。<br>请确认是通过 <code>python tools/dev_server.py</code> 启动，并访问 <code>/admin</code>。<br><small>' + esc(error.message) + '</small></div>';
        setStatus("读取失败。", "error");
      });
  }

  function saveContent() {
    if (!state || saveBtn.disabled) return;
    setBusy(true);
    setStatus("正在保存并重新生成 10 个页面…", "working");
    showLog("");
    fetch("/__content", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state)
    })
      .then(function (response) {
        return response.json().then(function (data) {
          return { ok: response.ok && data.ok, data: data };
        });
      })
      .then(function (result) {
        setBusy(false);
        if (result.ok) {
          dirty = false;
          setStatus(result.data.message || "已保存。", "success");
          showLog(result.data.log || "");
        } else {
          setStatus(result.data.message || "保存失败。", "error");
          showLog(result.data.log || "");
        }
      })
      .catch(function (error) {
        setBusy(false);
        setStatus("保存请求失败，请确认本地服务器仍在运行。", "error");
        showLog(error.message || String(error));
      });
  }

  function syncPublications() {
    if (syncBtn.disabled) return;
    setBusy(true);
    setStatus("正在同步论文数据，可能需要几十秒…", "working");
    showLog("");
    fetch("/__sync", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then(function (response) {
        return response.json();
      })
      .then(function (data) {
        setBusy(false);
        setStatus(data.message || (data.ok ? "论文同步完成。" : "论文同步未成功。"), data.ok ? "success" : "error");
        showLog(data.log || "");
      })
      .catch(function (error) {
        setBusy(false);
        setStatus("同步请求失败，请确认本地服务器仍在运行。", "error");
        showLog(error.message || String(error));
      });
  }

  tabsEl.addEventListener("click", function (event) {
    var button = event.target.closest("[data-tab]");
    if (!button) return;
    currentTab = button.getAttribute("data-tab");
    history.replaceState(null, "", "#" + currentTab);
    renderTab();
  });

  editorEl.addEventListener("input", function (event) {
    var target = event.target;
    if (!state) return;

    if (target.dataset.path) {
      setPath(state, target.dataset.path, target.value);
      markDirty();
      return;
    }

    if (target.dataset.list) {
      var list = listValue(target.dataset.list);
      var index = Number(target.dataset.index);
      if (list[index]) {
        list[index][target.dataset.key] = target.value;
        markDirty();
      }
    }
  });

  editorEl.addEventListener("click", function (event) {
    var button = event.target.closest("[data-action]");
    if (!button) return;
    var action = button.getAttribute("data-action");
    var listPath = button.getAttribute("data-list");
    var list = listValue(listPath);
    var index = Number(button.getAttribute("data-index"));

    if (action === "add") {
      var tab = tabById(currentTab);
      var item = null;
      (tab.items || []).forEach(function (candidate) {
        if (candidate.type === "list" && candidate.list === listPath) item = candidate;
      });
      var newEntry = {};
      (item && item.itemFields ? item.itemFields : []).forEach(function (field) {
        newEntry[field.key] = "";
      });
      list.push(newEntry);
      dirty = true;
      renderTab();
      return;
    }

    if (action === "remove") {
      if (!list[index]) return;
      if (!window.confirm("删除这一项？")) return;
      list.splice(index, 1);
      dirty = true;
      renderTab();
      return;
    }

    var targetIndex = action === "up" ? index - 1 : index + 1;
    if (targetIndex < 0 || targetIndex >= list.length) return;
    var temp = list[index];
    list[index] = list[targetIndex];
    list[targetIndex] = temp;
    dirty = true;
    renderTab();
  });

  saveBtn.addEventListener("click", saveContent);
  reloadBtn.addEventListener("click", function () {
    if (dirty && !window.confirm("放弃尚未保存的修改？")) return;
    loadContent();
  });
  syncBtn.addEventListener("click", syncPublications);

  document.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      saveContent();
    }
  });

  window.addEventListener("beforeunload", function (event) {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });

  var initialHash = (location.hash || "#site").replace("#", "");
  if (TABS.some(function (tab) { return tab.id === initialHash; })) {
    currentTab = initialHash;
  }
  renderTabs();
  renderTab();
  loadContent();
})();
