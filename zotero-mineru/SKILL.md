---
name: zotero-mineru
description: Parse Zotero PDF attachments with MinerU, generate mineru_<citekey>.md and mineru_<citekey>_index.json, attach them back to Zotero items, create Zotero child notes from project-specific UAV literature prompts, and summarize papers for the UAV swarm dissertation. Use when the user mentions Zotero + MinerU, PDF-to-Markdown parsing, attaching MinerU output to Zotero, creating section indexes, writing Zotero notes, or UAV DTA/DPP/DTAPP literature review.
---

# Zotero-MinerU

Use this skill for the Zotero -> MinerU -> indexed Markdown -> Zotero note workflow in the UAV swarm dissertation project.

## Core Workflow

1. Locate a Zotero item by item key or exact title.
2. List child attachments and select the PDF attachment.
3. Resolve the PDF local path through Zotero local API.
4. Use MinerU batch API to parse the PDF and download `full_zip_url`.
5. Extract `full.md`.
6. Resolve the paper citekey from Zotero BibTeX export; if unavailable, fall back to the Zotero item key.
7. Save Markdown as `mineru_<citekey>.md` and generate `mineru_<citekey>_index.json` from Markdown headings.
8. Save both files as standalone Zotero attachments through Zotero Connector.
9. Re-parent the attachments under the source Zotero item through Zotero MCP `write_item`.
10. Read `mineru_<citekey>_index.json`, then load only relevant ranges from `mineru_<citekey>.md`.
11. Choose the project prompt from `references/prompts.md`, generate a Chinese reading note, and write it as a Zotero child note when persistence is requested.
12. Verify by listing the Zotero item's children.

## Script

```powershell
python C:\Users\Sazon\.codex\skills\zotero-mineru\scripts\zotero_mineru.py --item-key 99UTG539 --work-dir .codex_tmp\mineru_99UTG539
python C:\Users\Sazon\.codex\skills\zotero-mineru\scripts\zotero_mineru.py --index-only --full-md path\to\full.md --item-key 99UTG539 --work-dir .codex_tmp\paper_key
python C:\Users\Sazon\.codex\skills\zotero-mineru\scripts\zotero_mineru.py --attach-only --item-key 99UTG539 --full-md path\to\mineru_<citekey>.md --index-json path\to\mineru_<citekey>_index.json
python C:\Users\Sazon\.codex\skills\zotero-mineru\scripts\zotero_mineru.py --write-note-only --item-key 99UTG539 --note-md path\to\literature_note.md --note-policy skip
```

Use `--cite-key <key>` to override the key used in file names. The script reads the MinerU token from `MINERU_TOKEN` first, then from Zotero `prefs.js` key `extensions.zotero.zoteromagic.minerU.token`. Never write tokens into project files.

## Prompt Selection

Read `references/prompts.md` when generating a paper analysis or Zotero note.

- Use the research article prompt for papers proposing algorithms, models, experiments, or systems.
- Use the survey paper prompt for review/survey papers that classify prior work.
- Map every paper to the dissertation logic: DTA (dynamic task allocation), DPP (dynamic path planning), or DTAPP (coupled dynamic task allocation and path planning).
- If uncertain whether a paper is a survey, inspect title, abstract, and section headings before choosing.

## Zotero Requirements

- Zotero local API must be running at `http://127.0.0.1:23119`.
- Zotero MCP plugin should run at `http://127.0.0.1:23120/mcp` for re-parenting and note writing.
- MCP `Write Operations` must be enabled for `write_item` and `write_note`; if not, ask the user to enable it in Zotero UI.
- Do not edit Zotero preferences directly to enable write operations.

## Zotero Notes vs MinerU Markdown

- `mineru_<citekey>.md` is a real Markdown file attachment. Use it as the machine-readable parsed full text.
- `mineru_<citekey>_index.json` is a line/section index for lightweight LLM reading.
- Zotero notes are stored as rich text/HTML, although plugins can accept Markdown-like input and convert it for display in the Zotero side pane.
- Best practice: keep MinerU Markdown as the source cache and Zotero notes as the human-readable project analysis.

## Notes

- MinerU CDN may require Clash/proxy rules for `cdn-mineru.openxlab.org.cn`.
- GPT/Zotero custom prompt tags may not be readable from plain preference files. If the user provides a tag prompt, reuse it as the canonical semantic template after removing plugin-specific JavaScript.
- Avoid duplicate notes: if a child note beginning with `[UAVSwarmProject] Literature Note` already exists, default to `--note-policy skip` unless the user asks to append or create another note.
