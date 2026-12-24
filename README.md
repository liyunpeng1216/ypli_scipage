# 李云鹏 · 个人主页

按你提供的课题组页面版式重构的个人学术主页：白底、深红导航、圆形院徽、面包屑、按年份分组的论文清单。全站只保留 5 个页面，同时带一个统一内容编辑入口和论文自动同步。

- 域名：`https://macromolecules.net.cn`
- 已生成 `CNAME`：`macromolecules.net.cn`
- 论文数据：25 篇，来自 ORCID
- 当前只保留：首页 / 研究方向 / 成果及论文 / 招生信息 / 联系我
- 已去掉：团队简介、组员介绍、课题组新闻、组内活动、毕业生去向

> 姓名、邮箱、论文和域名已按当前信息填写；研究方向文字是依据论文主题拟写的，招生名额、办公地址等部分仍需本人核对后修改。

## 页面结构

| 页面 | 文件 | 内容 |
| --- | --- | --- |
| 首页 | `index.html` | Banner、个人简介、研究方向卡片、常用链接、招生入口 |
| 研究方向 | `research.html` | 四个方向、研究路径、研究平台 |
| 成果及论文 | `publications.html` | 科研项目、科研基金、专利、获奖、其他成果、按年份分组的论文 |
| 招生信息 | `admissions.html` | 招生名额、申请步骤、FAQ |
| 联系我 | `contact.html` | 邮箱、地址、学术档案 |

## 统一内容编辑

不要再逐个改 5 个 HTML。启动本地服务器后访问：

```text
http://127.0.0.1:8000/admin
```

Windows 下直接双击 `edit.cmd`，或在终端运行：

```bash
python tools/dev_server.py --open-admin
```

编辑页包含 6 个栏目：站点设置、首页、研究方向、成果及论文、招生信息、联系我。

- 页面顶部“保存并生成页面”会写入 `data/site-content.json`，并重新生成 5 个 HTML。
- 站点名称、姓名、邮箱、招生年份、学术档案链接只需改一次，所有页面同步。
- “同步论文”按钮会调用 ORCID / WoS 同步脚本，然后重新生成页面。
- 文本中支持 `{{year}}`、`{{email}}`、`{{admissionsLink}}`、`{{publicationsLink}}`、`{{orcidLink}}`、`{{scholarLink}}` 等占位符。
- 不要在 `/admin` 之外直接改 HTML：HTML 是生成结果，下次保存会被覆盖。

## 本地预览

```bash
python tools/dev_server.py
```

打开 <http://127.0.0.1:8000/>。Windows 也可以双击 `preview.cmd`。

- 修改内容并保存，或修改 CSS / JS / 图片 / 论文数据后，浏览器自动刷新。
- 自动同步默认开启，启动时执行一次，之后每 1800 秒检查一次；没有配置数据源时不会请求外部接口。
- 关闭自动同步：`python tools/dev_server.py --no-auto-sync`
- 修改同步间隔：`python tools/dev_server.py --interval 600`
- 换端口：`python tools/dev_server.py --port 8001`

## 文件说明

| 文件/目录 | 用途 |
| --- | --- |
| `index.html` / `research.html` / `publications.html` / `admissions.html` / `contact.html` | 5 个生成页面 |
| `data/site-content.json` | 全站文字内容 |
| `tools/build_pages.py` | 根据内容文件生成 5 个页面 |
| `tools/admin.html` / `admin.css` / `admin.js` | 本地统一内容编辑器 |
| `data/publications.json` | 论文数据（由同步脚本生成） |
| `data/sync-config.json` | ORCID / WoS / 导入文件 / 显示数量等配置 |
| `data/manual-publications.json` | 手动条目、置顶、覆盖、排除与配图 |
| `data/imports/` | ResearchGate 的 BibTeX / RIS / JSON / DOI 列表 |
| `tools/sync_publications.py` | 论文同步脚本（只用 Python 标准库） |
| `tools/dev_server.py` | 本地预览、编辑器接口与自动同步 |
| `assets/seal.svg` | 圆形院徽占位 |
| `assets/figures/` | 演示论文配图 |
| `CNAME` | GitHub Pages 自定义域名 |
| `edit.cmd` / `preview.cmd` / `sync.cmd` | Windows 下双击编辑 / 预览 / 同步 |
| `.github/workflows/sync-publications.yml` | 可选的 GitHub Actions 定时同步 |
| `styles.css` / `script.js` | 页面样式与论文动态渲染 |
| `favicon.svg` / `og-cover.png` | 浏览器图标与分享封面 |

## 论文同步

当前 `data/sync-config.json` 已填写 ORCID，`display.maxPublications` 为 `0`，表示不限制篇数；目前同步结果为 25 篇。

```text
ORCID ─────────┐
Web of Science ─┤
ResearchGate 导入 ─┼─→ tools/sync_publications.py ─→ data/publications.json ─→ publications.html
人工条目 / 覆盖 ──┘
```

### ORCID

编辑 `data/sync-config.json` 的 `profile.orcid` 后运行：

```bash
python tools/sync_publications.py
```

如需只显示最近 12 篇，把 `display.maxPublications` 改为 `12`；改为 `0` 显示全部。

### Web of Science

1. 在 [Clarivate Developer Portal](https://developer.clarivate.com/) 申请 Web of Science Starter API Key。
2. 把 `.env.example` 复制为 `.env`，填写：

```dotenv
WOS_API_KEY=你的key
```

3. 运行同步脚本；不填 `query` 时默认按 ORCID 查询（`AI=(你的 ORCID)`）。未设置 `WOS_API_KEY` 时自动跳过 WoS。

### ResearchGate

ResearchGate 没有公开 API，也没有一键导出全部出版物的功能。支持把以下文件放入 `data/imports/`：

- `researchgate-dois.txt`：每行一个 DOI
- `researchgate.bib`
- `researchgate.ris`
- `researchgate.json`

格式见 [`data/imports/README.md`](data/imports/README.md)。

### 科研项目、基金、专利与获奖

在 `/admin` → 成果及论文中维护：

- **科研项目**：项目名称、来源、编号、角色、起止时间、经费
- **科研基金**：基金名称、来源、编号、角色、起止时间、经费
- **专利**：专利名称、申请号/授权号、发明人、状态、日期
- **获奖与荣誉**：奖项名称、颁奖单位、年份、级别
- **其他成果**：学术兼职、专著、标准等

每个栏目的标题都可以改。**列表为空时，页面不会显示该栏目**；以后有数据再添加即可。例如专利暂时没有，就保持空列表，等授权后再填。

### 手动覆盖与配图

在 `data/manual-publications.json` 中按 DOI 覆盖：

```json
{
  "overrides": {
    "10.1002/adma.202500001": {
      "authors": "Y. Li, ...",
      "image": "assets/figures/self-healing.png",
      "imageAlt": "图注"
    }
  },
  "featured": ["10.1002/adma.202500001"],
  "exclude": ["10.1002/adma.202400002"]
}
```

- `entries`：手动加入论文
- `overrides`：按 DOI 覆盖字段、作者标注、配图
- `featured`：置顶顺序
- `exclude`：排除论文
- 作者末尾加 `*` 表示通讯作者，`†` 表示共同一作

## 域名与部署

`CNAME` 已写入 `macromolecules.net.cn`，所有页面已生成：

- `<link rel="canonical">`
- `og:url`
- 绝对地址的 `og:image`

如果使用 GitHub Pages，在仓库 Settings → Pages 里填写 `macromolecules.net.cn`，然后配置 DNS；GitHub Pages 的 apex 域名需要添加对应的 A 记录。如果使用学校的服务器或其他托管，把域名解析到对应主机并在平台里绑定即可。

### 国内访问与托管建议

GitHub Pages 在国内不一定打不开，但速度和不稳定是常见情况；**即使绑定了自己的域名，流量最终仍然落到 GitHub Pages 的服务器上**，自定义域名不会改善这条链路。面向国内学生招生时，不建议把 GitHub Pages 当作唯一入口。

更合适的选择：

1. **学校或学院服务器**
   - 最稳妥，校园网和国内访问通常最好。
   - 如果学院有教师主页/服务器，把静态文件放上去，再把 `macromolecules.net.cn` 解析到学校主机即可。
   - 需要和学校网络中心确认是否允许外部域名解析、是否提供 HTTPS 证书。

2. **国内云静态托管 + CDN**
   - 阿里云 OSS、腾讯云 COS、七牛、华为云 OBS 都可以直接托管纯静态站点。
   - 使用中国大陆节点和 CDN 时，`macromolecules.net.cn` 需要完成 **ICP 备案**，并在托管平台绑定域名、开启 HTTPS。
   - 这是国内访问速度和稳定性最可控的方案。

3. **GitHub Pages 作为备份**
   - 继续用 GitHub 保存源码和 Actions 自动同步论文。
   - 如果主要用于海外访问，可以保留 GitHub Pages；国内主站建议另放一份到学校服务器或国内云。

`CNAME` 文件是给 GitHub Pages 用的；如果最终改用学校服务器或国内云，不要把 `CNAME` 当成 DNS 配置文件使用，而应在域名服务商处添加 A / CNAME 记录。当前域名还没有解析记录，需要到域名服务商处配置。

正式上线时可以不上传 `tools/`、`*.cmd`、`.env`、`.env.example`、`data/imports/` 等本地工具文件；如果启用 GitHub Actions 定时同步论文，则保留 `.github/`、`tools/` 和 `data/`。

### 可选：线上定时同步

仓库中的 `.github/workflows/sync-publications.yml` 会在每周一执行：

1. 同步 ORCID / WoS 论文
2. 重建 5 个页面
3. 只有 `data/publications.json` 或 HTML 发生变化时才提交

如需 WoS，在仓库 Settings → Secrets and variables → Actions 添加 `WOS_API_KEY`。

## 上线前核对

| 内容 | 修改位置 |
| --- | --- |
| 姓名、头衔、单位、邮箱 | `/admin` → 站点设置 |
| 首页 Banner、个人简介、招生提示 | `/admin` → 首页 |
| 研究方向文字 | `/admin` → 研究方向（目前按论文主题拟写，请核对） |
| 科研项目、基金、专利、获奖 | `/admin` → 成果及论文（空列表不显示） |
| 招生名额、步骤、FAQ | `/admin` → 招生信息 |
| 办公地址、办公室时间 | `/admin` → 联系我 |
| 院徽 | `assets/seal.svg`（当前是占位圆章，建议换成学校官方院徽） |
| 论文配图 | `data/manual-publications.json` → `overrides` |
| 分享封面 | `og-cover.png`（当前为首页截图） |

如果之后想重新加回团队页面，可以在 `tools/build_pages.py` 和 `tools/admin.js` 中扩展；当前版本只保留个人主页需要的 5 个页面。
