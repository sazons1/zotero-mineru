import argparse
import hashlib
import json
import mimetypes
import os
import re
import time
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None

ZOTERO_API = "http://127.0.0.1:23119"
ZOTERO_MCP = "http://127.0.0.1:23120/mcp"


def zotero_profile_dir():
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    root = Path(appdata) / "Zotero" / "Zotero"
    ini = root / "profiles.ini"
    if not ini.exists():
        return None
    text = ini.read_text(encoding="utf-8", errors="replace")
    current = {}
    profiles = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            if current:
                profiles.append(current)
            current = {}
        elif "=" in line:
            k, v = line.split("=", 1)
            current[k] = v
    if current:
        profiles.append(current)
    best = None
    for p in profiles:
        if "Path" not in p:
            continue
        path = root / p["Path"] if p.get("IsRelative", "1") == "1" else Path(p["Path"])
        if p.get("Default") == "1":
            return path
        best = best or path
    return best


def mineru_token():
    token = os.environ.get("MINERU_TOKEN")
    if token:
        return token
    profile = zotero_profile_dir()
    if not profile:
        raise SystemExit("Could not locate Zotero profile; set MINERU_TOKEN instead.")
    prefs = profile / "prefs.js"
    text = prefs.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'user_pref\("extensions\.zotero\.zoteromagic\.minerU\.token",\s*"([^"]+)"\);', text)
    if not m:
        raise SystemExit("MinerU token not found; set MINERU_TOKEN.")
    return m.group(1)


def api_get(path):
    req = urllib.request.Request(ZOTERO_API + path, headers={"Zotero-API-Version": "3"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def api_text(path):
    req = urllib.request.Request(ZOTERO_API + path, headers={"Zotero-API-Version": "3"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def find_pdf_attachment(item_key, preferred_pdf_key=None):
    if preferred_pdf_key:
        return preferred_pdf_key
    children = api_get(f"/api/users/0/items/{urllib.parse.quote(item_key)}/children")
    pdfs = []
    for child in children:
        data = child.get("data", child)
        if data.get("itemType") == "attachment":
            title = (data.get("title") or "").lower()
            content = (data.get("contentType") or "").lower()
            if "pdf" in title or "pdf" in content:
                pdfs.append(data.get("key") or child.get("key"))
    if not pdfs:
        raise SystemExit(f"No PDF attachment found under item {item_key}")
    return pdfs[0]


def attachment_path(attachment_key):
    url = api_text(f"/api/users/0/items/{urllib.parse.quote(attachment_key)}/file/view/url")
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme != "file":
        raise SystemExit(f"Unsupported file URL: {url}")
    return Path(urllib.parse.unquote(parsed.path.lstrip("/")))


def safe_filename_part(value):
    value = (value or "").strip()
    value = re.sub(r"[^A-Za-z0-9_.-]+", "_", value)
    value = value.strip("._-")
    return value or "unknown"


def citation_key(item_key, override=None):
    if override:
        return safe_filename_part(override)
    if not item_key:
        return "unknown"
    try:
        bibtex = api_text(f"/api/users/0/items/{urllib.parse.quote(item_key)}?format=bibtex")
        match = re.search(r"@\w+\{\s*([^,\s]+)\s*,", bibtex)
        if match:
            return safe_filename_part(match.group(1))
    except Exception:
        pass
    return safe_filename_part(item_key)


def parse_with_mineru(pdf_path, out_dir):
    if requests is None:
        raise SystemExit("requests is required for MinerU API calls")
    token = mineru_token()
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    payload = {
        "files": [{"name": re.sub(r"[^A-Za-z0-9_.-]", "_", pdf_path.name), "data_id": pdf_path.stem[:80]}],
        "model_version": "vlm",
        "language": "en",
        "enable_formula": True,
        "enable_table": True,
    }
    res = requests.post("https://mineru.net/api/v4/file-urls/batch", headers=headers, json=payload, timeout=60)
    res.raise_for_status()
    data = res.json()
    if data.get("code") != 0:
        raise SystemExit(json.dumps(data, ensure_ascii=False))
    batch_id = data["data"]["batch_id"]
    upload_url = data["data"]["file_urls"][0]
    with pdf_path.open("rb") as f:
        up = requests.put(upload_url, data=f, timeout=300)
    up.raise_for_status()
    result_url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
    for _ in range(90):
        time.sleep(10)
        r = requests.get(result_url, headers=headers, timeout=60)
        r.raise_for_status()
        result = r.json()
        (out_dir / "mineru_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        item = result.get("data", {}).get("extract_result", [{}])[0]
        state = item.get("state")
        if state == "done":
            zip_url = item["full_zip_url"]
            z = requests.get(zip_url, timeout=300)
            z.raise_for_status()
            zip_path = out_dir / "mineru_result.zip"
            zip_path.write_bytes(z.content)
            extract_dir = out_dir / "extract"
            with zipfile.ZipFile(zip_path) as archive:
                archive.extractall(extract_dir)
            fulls = list(extract_dir.rglob("full.md"))
            if not fulls:
                raise SystemExit("MinerU completed but full.md was not found in the zip")
            return fulls[0]
        if state == "failed":
            raise SystemExit(json.dumps(item, ensure_ascii=False))
    raise SystemExit(f"MinerU timed out for batch {batch_id}")


def build_index(full_md, out_dir, item_key=None, pdf_key=None, cite_key=None):
    text = full_md.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    headings = []
    pat = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    for i, line in enumerate(lines, 1):
        m = pat.match(line)
        if m:
            headings.append({"level": len(m.group(1)), "title": m.group(2).strip(), "start_line": i})
    for idx, h in enumerate(headings):
        end = len(lines)
        for nxt in headings[idx + 1:]:
            if nxt["level"] <= h["level"]:
                end = nxt["start_line"] - 1
                break
        h["end_line"] = end
        chunk = "\n".join(lines[h["start_line"] - 1:end])
        h["char_count"] = len(chunk)
    attach_dir = out_dir / "zotero_attach"
    attach_dir.mkdir(parents=True, exist_ok=True)
    cite = citation_key(item_key, cite_key)
    full_name = f"mineru_{cite}.md"
    index_name = f"mineru_{cite}_index.json"
    full_out = attach_dir / full_name
    index_out = attach_dir / index_name
    full_out.write_text(text, encoding="utf-8")
    index = {
        "zotero_item_key": item_key,
        "zotero_pdf_attachment_key": pdf_key,
        "citation_key": cite,
        "mineru_full_md": full_name,
        "source_full_md_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "line_count": len(lines),
        "section_count": len(headings),
        "sections": headings,
    }
    index_out.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return full_out, index_out


def save_standalone(path, title, content_type=None):
    before = attachment_keys_by_title(title)
    data = path.read_bytes()
    meta = {"sessionID": str(uuid.uuid4()), "title": title, "url": path.resolve().as_uri()}
    headers = {
        "Content-Type": content_type or mimetypes.guess_type(str(path))[0] or "application/octet-stream",
        "Content-Length": str(len(data)),
        "X-Metadata": json.dumps(meta, ensure_ascii=False),
    }
    req = urllib.request.Request(ZOTERO_API + "/connector/saveStandaloneAttachment", data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status != 201:
            raise SystemExit(f"Attachment save failed for {title}: HTTP {r.status}")
    for _ in range(20):
        time.sleep(0.5)
        after = attachment_keys_by_title(title)
        created = sorted(after - before)
        if created:
            if len(created) > 1:
                raise SystemExit(f"Saved {title}, but multiple new matching attachments appeared: {created}")
            return created[0]
    raise SystemExit(f"Saved {title} but could not identify the new attachment key")


def attachment_keys_by_title(title):
    results = api_get(f"/api/users/0/items?q={urllib.parse.quote(title)}")
    keys = set()
    for row in results:
        data = row.get("data", row)
        if data.get("itemType") == "attachment" and data.get("title") == title:
            key = data.get("key") or row.get("key")
            if key:
                keys.add(key)
    return keys


def mcp_tool(name, arguments):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    if requests is None:
        raise SystemExit("requests is required for Zotero MCP operations")
    r = requests.post(ZOTERO_MCP, headers={"Content-Type": "application/json", "Accept": "application/json"}, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise SystemExit(json.dumps(data["error"], ensure_ascii=False, indent=2))
    return data["result"]


def reparent(parent_key, attachment_keys):
    return mcp_tool("write_item", {"action": "reparent", "attachmentKeys": attachment_keys, "parentKey": parent_key})


def existing_literature_notes(parent_key, prefix="[UAVSwarmProject] Literature Note"):
    notes = []
    children = api_get(f"/api/users/0/items/{urllib.parse.quote(parent_key)}/children")
    for child in children:
        data = child.get("data", child)
        key = data.get("key") or child.get("key")
        if data.get("itemType") != "note" or not key:
            continue
        detail = api_get(f"/api/users/0/items/{urllib.parse.quote(key)}")
        note_html = detail.get("data", detail).get("note", "")
        if prefix in note_html:
            notes.append(key)
    return notes


def write_note(parent_key, note_md, tags=None, policy="skip"):
    content = Path(note_md).read_text(encoding="utf-8", errors="replace")
    existing = existing_literature_notes(parent_key)
    if existing and policy == "skip":
        return {"action": "skip", "reason": "existing literature note", "noteKeys": existing}
    if existing and policy == "append":
        return mcp_tool("write_note", {"action": "append", "noteKey": existing[0], "content": "\n\n" + content, "tags": tags or ["UAVSwarmProject", "Literature Note"]})
    if existing and policy == "error":
        raise SystemExit(f"Existing literature note(s) found under {parent_key}: {existing}")
    return mcp_tool("write_note", {"action": "create", "parentKey": parent_key, "content": content, "tags": tags or ["UAVSwarmProject", "Literature Note"]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--item-key")
    ap.add_argument("--pdf-key")
    ap.add_argument("--work-dir", default=".codex_tmp/zotero_mineru")
    ap.add_argument("--full-md")
    ap.add_argument("--index-json")
    ap.add_argument("--note-md")
    ap.add_argument("--cite-key")
    ap.add_argument("--index-only", action="store_true")
    ap.add_argument("--attach-only", action="store_true")
    ap.add_argument("--write-note-only", action="store_true")
    ap.add_argument("--note-policy", choices=["skip", "append", "create", "error"], default="skip")
    args = ap.parse_args()
    out_dir = Path(args.work_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.index_only:
        if not args.full_md:
            raise SystemExit("--index-only requires --full-md")
        full_out, index_out = build_index(Path(args.full_md), out_dir, args.item_key, args.pdf_key, args.cite_key)
        print(json.dumps({"full_md": str(full_out), "index_json": str(index_out)}, ensure_ascii=False, indent=2))
        return

    if args.write_note_only:
        if not (args.item_key and args.note_md):
            raise SystemExit("--write-note-only requires --item-key --note-md")
        result = write_note(args.item_key, args.note_md, policy=args.note_policy)
        print(json.dumps({"item_key": args.item_key, "note_md": args.note_md, "write_note": result}, ensure_ascii=False, indent=2))
        return

    if args.attach_only:
        if not (args.item_key and args.full_md and args.index_json):
            raise SystemExit("--attach-only requires --item-key --full-md --index-json")
        full_path = Path(args.full_md)
        index_path = Path(args.index_json)
        full_key = save_standalone(full_path, full_path.name, "text/markdown; charset=utf-8")
        index_key = save_standalone(index_path, index_path.name, "application/octet-stream")
        result = reparent(args.item_key, [full_key, index_key])
        print(json.dumps({"full_key": full_key, "index_key": index_key, "reparent": result}, ensure_ascii=False, indent=2))
        return

    if not args.item_key:
        raise SystemExit("--item-key is required")
    pdf_key = find_pdf_attachment(args.item_key, args.pdf_key)
    pdf_path = attachment_path(pdf_key)
    full = parse_with_mineru(pdf_path, out_dir)
    full_out, index_out = build_index(full, out_dir, args.item_key, pdf_key, args.cite_key)
    full_key = save_standalone(full_out, full_out.name, "text/markdown; charset=utf-8")
    index_key = save_standalone(index_out, index_out.name, "application/octet-stream")
    result = reparent(args.item_key, [full_key, index_key])
    children = api_get(f"/api/users/0/items/{urllib.parse.quote(args.item_key)}/children")
    print(json.dumps({"item_key": args.item_key, "pdf_key": pdf_key, "full_key": full_key, "index_key": index_key, "reparent": result, "children": children}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
