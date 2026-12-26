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
        { type: "field", path: "site.admissionHeadline", label: "招生标题（页头 / 首页）", input: "text", hint: "直接显示在页头右上角和首页招生横幅，如 2027 级硕士招生中；留空则用「年份 + 招生状态」组合" },
        { type: "field", path: "site.admissionYear", label: "招生年份（Banner 按钮用）", input: "text", hint: "例如 2027" },
        { type: "field", path: "site.admissionLabel", label: "招生状态（备用）", input: "text", hint: "当上面招生标题留空时，与年份组合显示" },
        { type: "field", path: "site.admissionBadge", label: "招生徽章文字", input: "text" },
        { type: "field", path: "site.sealAlt", label: "院徽替代文字", input: "text", hint: "用于无障碍阅读，不会显示在页面上" },
        { type: "field", path: "site.domain", label: "网站域名", input: "text", hint: "如 https://lab.example.edu.cn；用于 canonical 与分享链接，可留空" },
        { type: "field", path: "site.bingVerification", label: "Bing 验证码", input: "text", hint: "Bing Webmaster Tools 的 HTML meta 验证码（content 的值），留空不输出" },
        { type: "field", path: "site.googleVerification", label: "Google 验证码", input: "text", hint: "Google Search Console 的 HTML 标记验证码，留空不输出" },
        { type: "field", path: "site.baiduVerification", label: "百度验证码", input: "text", hint: "百度搜索资源平台的 HTML 标签验证码，留空不输出" },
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
      desc: "首页 Banner、个人简介和招生信息。研究方向卡片会自动取自“研究方向”。",
      items: [
        {
          type: "note",
          html: "首页的研究方向卡片自动取自“研究方向”，有几项显示几项，无需重复填写。"
        },
        { type: "field", path: "home.bannerKicker", label: "Banner 小字", input: "text" },
        { type: "field", path: "home.bannerTitle", label: "Banner 主标题", input: "textarea", rows: 3, hint: "可使用换行，页面会分成两行显示" },
        { type: "field", path: "home.bannerLead", label: "Banner 说明", input: "textarea", rows: 3 },
        { type: "field", path: "home.bio", label: "首页个人简介", input: "textarea", rows: 6 },
        { type: "field", path: "admissions.title", label: "招生信息板块标题", input: "text", hint: "默认 招生信息" },
        { type: "field", path: "admissions.bannerText", label: "招生横幅说明", input: "textarea", rows: 2 },
        { type: "field", path: "admissions.lead", label: "招生说明", input: "textarea", rows: 3 }
      ]
    },
    {
      id: "research",
      label: "研究方向",
      title: "研究方向",
      desc: "研究方向列表，条目数量不限；每项可选配图。",
      items: [
        { type: "field", path: "research.lead", label: "页面导语", input: "textarea", rows: 3 },
        {
          type: "list",
          list: "research.directions",
          label: "研究方向",
          desc: "首页显示每项的前两句 short，研究方向页显示 long 和配图。条目可自由增删。",
          itemLabel: "方向",
          itemFields: [
            { key: "title", label: "标题", input: "text" },
            { key: "short", label: "首页简介", input: "textarea", rows: 2 },
            { key: "long", label: "研究方向页正文", input: "textarea", rows: 4 },
            { key: "tags", label: "关键词", input: "text", hint: "用逗号分隔" },
            { key: "image", label: "配图路径", input: "text", hint: "如 assets/figures/direction-polyolefin.svg；留空则不显示图" },
            { key: "imageAlt", label: "配图说明", input: "text" }
          ]
        }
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
            { key: "period", label: "起止时间", input: "text", hint: "如 2025–2028" }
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
            { key: "period", label: "起止时间", input: "text" }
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
      id: "gallery",
      label: "科研数据及成果展示",
      title: "科研数据及成果展示",
      desc: "按小标题分组展示实验图片，每组图片数量不限。",
      items: [
        { type: "field", path: "gallery.title", label: "页面标题", input: "text" },
        { type: "field", path: "gallery.lead", label: "页面导语", input: "textarea", rows: 3 },
        {
          type: "list",
          list: "gallery.groups",
          label: "图片分类",
          desc: "每个分类会显示成一个小标题 + 下方图片网格；分类可自由增删、调序。",
          itemLabel: "分类",
          itemFields: [
            { key: "title", label: "分类标题", input: "text" },
            { key: "desc", label: "分类说明", input: "textarea", rows: 2 },
            { key: "images", label: "图片列表", input: "textarea", rows: 6, hint: "每行一张：图片路径 | 图片说明（说明可省略）。图片放到 assets/gallery/ 下，例如 assets/gallery/xxx.jpg" }
          ]
        }
      ]
    },
    {
      id: "news",
      label: "新闻动态",
      title: "新闻动态",
      desc: "新闻列表的标题、日期与可选链接。按日期倒序显示。",
      items: [
        { type: "field", path: "news.title", label: "页面标题", input: "text" },
        {
          type: "list",
          list: "news.items",
          label: "新闻条目",
          desc: "每条包含日期、标题与可选链接；链接可填站内页面（如 publications.html）或外部网址。",
          itemLabel: "新闻",
          itemFields: [
            { key: "date", label: "日期", input: "text", hint: "例如 2026-12-25" },
            { key: "title", label: "标题", input: "text" },
            { key: "url", label: "链接", input: "text", hint: "可留空；填写后标题可点击" }
          ]
        }
      ]
    },
    {
      id: "contact",
      label: "联系我们",
      title: "联系我们",
      desc: "联系我们页面：开头说明、联系人、地址邮编、培养计划流程与地图。",
      items: [
        { type: "field", path: "contact.title", label: "页面标题", input: "text" },
        { type: "field", path: "contact.intro", label: "开头说明", input: "textarea", rows: 4, hint: "页面上会加粗显示" },
        { type: "field", path: "contact.person", label: "联系人", input: "text", hint: "例如 李云鹏 副教授" },
        { type: "field", path: "contact.address", label: "地址", input: "text" },
        { type: "field", path: "contact.postcode", label: "邮编", input: "text" },
        { type: "field", path: "contact.processTitle", label: "流程标题", input: "text" },
        {
          type: "list",
          list: "contact.steps",
          label: "申请流程",
          desc: "按顺序编号显示；说明可留空。",
          itemLabel: "步骤",
          itemFields: [
            { key: "title", label: "小标题", input: "text" },
            { key: "desc", label: "说明", input: "textarea", rows: 2 }
          ]
        },
        { type: "field", path: "contact.mapLat", label: "地图纬度", input: "text", hint: "高德坐标系（GCJ-02）；留空则不显示交互地图" },
        { type: "field", path: "contact.mapLng", label: "地图经度", input: "text" },
        { type: "field", path: "contact.mapZoom", label: "地图缩放级别", input: "text", hint: "15–18 较合适，例如 16" },
        { type: "field", path: "contact.mapImage", label: "地图图片路径", input: "text", hint: "可选；填了静态图片会替换交互地图" },
        { type: "field", path: "contact.mapAlt", label: "地图图片说明", input: "text" },
        { type: "field", path: "contact.mapTitle", label: "定位卡片标题", input: "text" },
        { type: "field", path: "contact.mapSub", label: "定位卡片副标题", input: "text" },
        { type: "field", path: "contact.mapUrl", label: "高德地图链接", input: "text", hint: "例如 https://uri.amap.com/marker?position=经度,纬度&name=名称" },
        { type: "field", path: "contact.mapBaiduUrl", label: "百度地图链接", input: "text", hint: "可留空" }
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
