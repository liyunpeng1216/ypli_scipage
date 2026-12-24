# ResearchGate 导入文件夹

ResearchGate 没有公开的论文列表 API，也不支持一次导出全部出版物。因此本项目提供本地导入接口：把从 ResearchGate 获取的 BibTeX / RIS / DOI 列表放到本文件夹，`tools/sync_publications.py` 会统一合并、去重并写入主页数据。

支持以下文件（路径在 `data/sync-config.json` 的 `researchGate.importFiles` 中配置）：

## 1. `researchgate-dois.txt`（最省事）

每行一个 DOI，可以带 `https://doi.org/` 前缀，`#` 开头为注释：

```text
# 从 ResearchGate 论文页复制 DOI
10.1002/adma.202500001
10.1039/d4mh01234a
```

脚本会通过 OpenAlex 补全标题、作者、期刊、年份和开放获取 PDF 链接。

## 2. `researchgate.bib`（BibTeX）

把单篇论文的 BibTeX 引用合并到同一个 `.bib` 文件即可，支持 `@article`、`@inproceedings`、`@incollection`、`@book` 等：

```bibtex
@article{lin2026ionogel,
  title   = {A Self-Healing Ionogel for Epidermal Sensing},
  author  = {Lin, Qinghe and Zhou, Yu'an},
  journal = {Advanced Materials},
  year    = {2026},
  doi     = {10.1002/adma.202500001}
}
```

## 3. `researchgate.ris`（RIS）

```text
TY  - JOUR
TI  - Hydrogel Electrodes for Long-Term ECG
AU  - Lin, Qinghe
AU  - Zhao, Lingyu
PY  - 2025
JO  - Advanced Healthcare Materials
DO  - 10.1002/adhm.202500002
ER  -
```

## 4. `researchgate.json`

数组，或 `{ "publications": [...] }`：

```json
{
  "publications": [
    {
      "title": "A Paper Title",
      "authors": "Qinghe Lin*, Ada Lovelace",
      "venue": "Journal Name",
      "year": 2026,
      "doi": "10.1000/example",
      "topics": ["wearable"]
    }
  ]
}
```

## 合并规则

- ORCID、Web of Science、ResearchGate 导入和人工条目会按 DOI 去重；没有 DOI 时按标题 + 年份去重。
- 有 DOI 的记录优先放在 `doi:` 键下，便于人工覆盖。
- 置顶、覆盖、排除请写在 `data/manual-publications.json`，不要直接改 `data/publications.json`（后者会被同步脚本重写）。
- 导入条目不受 `includeTypes` 过滤，方便保留书章、会议论文或其他类型。
