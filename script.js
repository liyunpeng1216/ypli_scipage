/* =========================================================
   林清和课题组 · 页面交互
   论文数据加载 / 年份分组 / 复制邮箱 / 示例链接提示
   ========================================================= */
(function () {
  "use strict";

  var pubList = document.querySelector("[data-pub-list]");
  var pubCountEl = document.querySelector("[data-pub-count]");
  var pubUpdatedEl = document.querySelector("[data-pub-updated]");

  function safeLink(value) {
    if (!value) return "";
    var text = String(value).trim();
    return /^https?:\/\//i.test(text) ? text : "";
  }

  function safeMedia(value) {
    if (!value) return "";
    var text = String(value).trim();
    if (/^https?:\/\//i.test(text)) return text;
    if (/^(\.\/)?(assets|images|uploads)\//.test(text)) return text;
    if (/^data:image\//i.test(text)) return text;
    return "";
  }

  function appendAuthors(target, value) {
    var raw = Array.isArray(value) ? value.join(", ") : String(value || "");
    var parts = raw.split(/\s*,\s*/).filter(Boolean);

    parts.forEach(function (part, index) {
      var match = part.match(/^(.*?)([*†‡]+)$/);
      target.appendChild(document.createTextNode(match ? match[1] : part));
      if (match) {
        var sup = document.createElement("sup");
        sup.textContent = match[2];
        target.appendChild(sup);
      }
      if (index < parts.length - 1) {
        target.appendChild(document.createTextNode(", "));
      }
    });
  }

  function appendTitle(target, item) {
    var span = document.createElement("span");
    span.className = "pub-title-text";

    var href = "";
    if (safeLink(item.url)) {
      href = safeLink(item.url);
    } else if (item.doi) {
      href = "https://doi.org/" + encodeURI(String(item.doi));
    }

    if (href && !item.placeholder) {
      var link = document.createElement("a");
      link.href = href;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = item.title || "";
      span.appendChild(link);
    } else {
      span.textContent = item.title || "";
    }
    target.appendChild(span);
  }

  function makePlaceholder(label) {
    var link = document.createElement("a");
    link.href = "#";
    link.className = "pub-doi";
    link.setAttribute("data-placeholder", "");
    link.textContent = label;
    return link;
  }

  function buildCitation(item) {
    var citation = document.createElement("p");
    citation.className = "pub-citation";

    var authorsRaw = Array.isArray(item.authors) ? item.authors.join(", ") : String(item.authors || "");
    if (authorsRaw) {
      appendAuthors(citation, item.authors);
      citation.appendChild(document.createTextNode(/[.!?]$/.test(authorsRaw.trim()) ? " " : ". "));
    }

    appendTitle(citation, item);
    citation.appendChild(document.createTextNode(/[.!?]$/.test(String(item.title || "").trim()) ? " " : ". "));

    if (item.venue) {
      var journal = document.createElement("span");
      journal.className = "pub-journal";
      journal.textContent = item.venue;
      citation.appendChild(journal);
      citation.appendChild(document.createTextNode(" "));
    }

    if (item.year) {
      citation.appendChild(document.createTextNode(String(item.year)));
      citation.appendChild(document.createTextNode(". "));
    }

    if (item.placeholder) {
      citation.appendChild(makePlaceholder("DOI"));
    } else if (item.doi) {
      var doi = document.createElement("a");
      doi.className = "pub-doi";
      doi.href = "https://doi.org/" + encodeURI(String(item.doi));
      doi.target = "_blank";
      doi.rel = "noopener";
      doi.textContent = "https://doi.org/" + String(item.doi);
      citation.appendChild(doi);
    } else if (safeLink(item.url)) {
      var source = document.createElement("a");
      source.className = "pub-doi";
      source.href = safeLink(item.url);
      source.target = "_blank";
      source.rel = "noopener";
      source.textContent = "查看原文";
      citation.appendChild(source);
    }

    if (!item.placeholder && safeLink(item.pdf)) {
      citation.appendChild(document.createTextNode(" "));
      var pdf = document.createElement("a");
      pdf.className = "pub-doi";
      pdf.href = safeLink(item.pdf);
      pdf.target = "_blank";
      pdf.rel = "noopener";
      pdf.textContent = "[PDF]";
      citation.appendChild(pdf);
    }

    return citation;
  }

  function createFigure(item) {
    var src = safeMedia(item.image);
    if (!src) return null;

    var figure = document.createElement("figure");
    figure.className = "pub-figure";

    var img = document.createElement("img");
    img.src = src;
    img.alt = item.imageAlt || item.title || "";
    img.loading = "lazy";
    img.decoding = "async";
    figure.appendChild(img);

    if (item.imageCaption) {
      var caption = document.createElement("figcaption");
      caption.textContent = item.imageCaption;
      figure.appendChild(caption);
    }

    return figure;
  }

  function createRow(item, number) {
    var row = document.createElement("article");
    row.className = "pub-row";

    var num = document.createElement("span");
    num.className = "pub-num";
    num.textContent = String(number);
    row.appendChild(num);

    var body = document.createElement("div");
    body.className = "pub-body";
    body.appendChild(buildCitation(item));

    var figure = createFigure(item);
    if (figure) body.appendChild(figure);
    row.appendChild(body);

    return row;
  }

  function renderPublications(data) {
    if (!pubList || !Array.isArray(data.publications)) return;
    var items = data.publications.filter(function (item) {
      return item && item.title;
    });
    if (!items.length) return;

    // 按年份倒序，保持同一年内同步脚本给出的顺序（置顶条目仍排在前面）。
    items = items
      .map(function (item, index) { return { item: item, index: index }; })
      .sort(function (a, b) {
        var ya = Number(a.item.year) || 0;
        var yb = Number(b.item.year) || 0;
        if (ya !== yb) return yb - ya;
        return a.index - b.index;
      })
      .map(function (entry) { return entry.item; });

    var groups = [];
    var groupMap = {};
    items.forEach(function (item) {
      var year = item.year ? String(item.year) : "其他";
      if (!groupMap[year]) {
        groupMap[year] = { year: year, items: [] };
        groups.push(groupMap[year]);
      }
      groupMap[year].items.push(item);
    });

    var fragment = document.createDocumentFragment();
    var total = items.length;
    var position = 0;

    groups.forEach(function (group) {
      var heading = document.createElement("h2");
      heading.className = "pub-year-title";
      heading.textContent = group.year;
      fragment.appendChild(heading);

      group.items.forEach(function (item) {
        var number = total - position;
        fragment.appendChild(createRow(item, number));
        position += 1;
      });
    });

    while (pubList.firstChild) pubList.removeChild(pubList.firstChild);
    pubList.appendChild(fragment);

    if (pubCountEl) pubCountEl.textContent = String(total);

    if (pubUpdatedEl) {
      var sources = Array.isArray(data.sources) ? data.sources : [];
      var isDemo = sources.indexOf("demo") !== -1;
      var match = String(data.generatedAt || "").match(/^(\d{4})-(\d{2})/);
      pubUpdatedEl.textContent = (!isDemo && match) ? " · 更新于 " + match[1] + "." + match[2] : "";
    }
  }

  function loadData() {
    if (typeof window.fetch !== "function") return;
    window.fetch("data/publications.json?v=" + Date.now(), { cache: "no-store" })
      .then(function (response) {
        return response.ok ? response.json() : null;
      })
      .then(function (data) {
        if (!data) return;
        if (pubList) renderPublications(data);
      })
      .catch(function () {
        // 直接以 file:// 打开时保留 HTML 中的静态论文列表。
      });
  }

  /* ---------- 复制邮箱 ---------- */
  var toast = document.querySelector(".toast");
  var toastTimer = null;

  function showToast(message) {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      toast.classList.remove("is-visible");
    }, 2400);
  }

  function fallbackCopy(text) {
    var textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.left = "-9999px";
    document.body.appendChild(textarea);
    textarea.select();

    var succeeded = false;
    try {
      succeeded = document.execCommand("copy");
    } catch (e) {}
    document.body.removeChild(textarea);
    return succeeded;
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy") || "";
      var label = button.querySelector("span");
      var original = label ? label.textContent : "";

      function markCopied(ok) {
        if (!ok) {
          showToast("复制失败，请手动选择邮箱地址复制");
          return;
        }
        button.classList.add("is-copied");
        if (label) label.textContent = "已复制";
        showToast("邮箱已复制");
        window.setTimeout(function () {
          button.classList.remove("is-copied");
          if (label) label.textContent = original;
        }, 1800);
      }

      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(function () {
          markCopied(true);
        }).catch(function () {
          markCopied(fallbackCopy(text));
        });
      } else {
        markCopied(fallbackCopy(text));
      }
    });
  });

  /* ---------- 示例链接 ---------- */
  document.addEventListener("click", function (event) {
    var link = event.target && event.target.closest ? event.target.closest("[data-placeholder]") : null;
    if (!link) return;
    event.preventDefault();
    showToast("示例链接：请同步真实论文数据，或替换为论文的 DOI / PDF 地址");
  });

  /* ---------- 版权年份 ---------- */
  var yearEl = document.querySelector("[data-year]");
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  loadData();
})();
