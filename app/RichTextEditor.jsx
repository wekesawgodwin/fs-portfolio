"use client";

import { useEffect, useRef, useState } from "react";
import { adminHeaders, apiRequest, assetUrl } from "./apiClient";

const controls = [
  ["H2", "formatBlock", "h2", "Section heading"],
  ["H3", "formatBlock", "h3", "Subheading"],
  ["B", "bold", null, "Bold"],
  ["I", "italic", null, "Italic"],
  ["U", "underline", null, "Underline"],
  ["• List", "insertUnorderedList", null, "Bullet list"],
  ["1. List", "insertOrderedList", null, "Numbered list"],
];

export default function RichTextEditor({ value, onChange, token }) {
  const editorRef = useRef(null);
  const fileRef = useRef(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (editorRef.current && editorRef.current.innerHTML !== value && document.activeElement !== editorRef.current) {
      editorRef.current.innerHTML = value || "";
    }
  }, [value]);

  function command(name, argument = null) {
    editorRef.current?.focus();
    document.execCommand(name, false, argument);
    onChange(editorRef.current?.innerHTML || "");
  }

  function insert(html) {
    command("insertHTML", html);
  }

  function addLink() {
    const url = window.prompt("Paste the destination URL");
    if (url) command("createLink", url);
  }

  async function uploadImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setNotice("");
    try {
      const body = new FormData();
      body.append("file", file);
      const data = await apiRequest("/api/v1/admin/media", { method: "POST", headers: adminHeaders(token), body });
      insert(`<figure><img src="${assetUrl(data.url)}" alt="${file.name.replace(/[<>\"]/g, "")}"><figcaption>Write an image caption</figcaption></figure><p><br></p>`);
    } catch (error) {
      setNotice(error.message);
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  return (
    <div className="rich-editor">
      <div className="editor-toolbar" role="toolbar" aria-label="Article formatting">
        {controls.map(([label, name, argument, title]) => <button key={label} title={title} type="button" onMouseDown={(event) => { event.preventDefault(); command(name, argument); }}>{label}</button>)}
        <button type="button" title="Block quote" onMouseDown={(event) => { event.preventDefault(); command("formatBlock", "blockquote"); }}>❝</button>
        <button type="button" title="Add link" onMouseDown={(event) => { event.preventDefault(); addLink(); }}>Link</button>
        <button type="button" title="Insert table" onMouseDown={(event) => { event.preventDefault(); insert("<table><thead><tr><th>Column one</th><th>Column two</th></tr></thead><tbody><tr><td>Value</td><td>Value</td></tr><tr><td>Value</td><td>Value</td></tr></tbody></table><p><br></p>"); }}>Table</button>
        <button type="button" title="Insert code block" onMouseDown={(event) => { event.preventDefault(); insert('<pre><code class="language-python"># Write code here\n</code></pre><p><br></p>'); }}>{"</>"}</button>
        <button type="button" title="Divider" onMouseDown={(event) => { event.preventDefault(); insert("<hr><p><br></p>"); }}>—</button>
        <button type="button" title="Upload image" disabled={uploading} onClick={() => fileRef.current?.click()}>{uploading ? "Uploading…" : "Image"}</button>
        <button type="button" title="Remove formatting" onMouseDown={(event) => { event.preventDefault(); command("removeFormat"); }}>Clear</button>
        <input ref={fileRef} hidden type="file" accept="image/jpeg,image/png,image/webp,image/gif" onChange={uploadImage} />
      </div>
      <div ref={editorRef} className="editor-canvas article-content" contentEditable suppressContentEditableWarning data-placeholder="Begin with the idea worth sharing…" onInput={(event) => onChange(event.currentTarget.innerHTML)} />
      <div className="editor-foot"><span>Images: JPG, PNG, WebP or GIF · 5 MB max</span><span>{notice || "HTML is sanitized by the API before publication."}</span></div>
    </div>
  );
}
