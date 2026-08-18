"use client";

// Generic bulk-list editor reused for Principles, Socials, Skill Groups, and
// Education -- all four are small, rarely-reordered lists backed by a
// PUT-the-whole-list admin endpoint, so one component covers all of them
// instead of four bespoke ones.

export default function AdminListEditor({ title, hint, items, onChange, fields, onSave, saving, addLabel = "+ Add" }) {
  function updateItem(index, key, value) {
    onChange(items.map((item, i) => (i === index ? { ...item, [key]: value } : item)));
  }

  function addItem() {
    const blank = Object.fromEntries(fields.map((field) => [field.key, field.type === "tags" ? [] : ""]));
    onChange([...items, blank]);
  }

  function removeItem(index) {
    onChange(items.filter((_, i) => i !== index));
  }

  function move(index, delta) {
    const target = index + delta;
    if (target < 0 || target >= items.length) return;
    const next = [...items];
    [next[index], next[target]] = [next[target], next[index]];
    onChange(next);
  }

  return (
    <div className="content-list-editor">
      <div className="content-list-editor-head">
        <div><h3>{title}</h3>{hint && <p>{hint}</p>}</div>
        <button type="button" onClick={addItem}>{addLabel}</button>
      </div>
      {items.length === 0 && <div className="admin-empty">Nothing here yet — add one to get started.</div>}
      {items.map((item, index) => (
        <div className="content-list-row" key={index}>
          <div className="content-list-row-fields">
            {fields.map((field) => (
              <label key={field.key}>
                {field.label}
                {field.type === "textarea" ? (
                  <textarea rows={3} value={item[field.key] || ""} onChange={(event) => updateItem(index, field.key, event.target.value)} />
                ) : field.type === "tags" ? (
                  <input
                    value={(item[field.key] || []).join(", ")}
                    placeholder="Comma-separated"
                    onChange={(event) => updateItem(index, field.key, event.target.value.split(",").map((v) => v.trim()).filter(Boolean))}
                  />
                ) : (
                  <input value={item[field.key] || ""} onChange={(event) => updateItem(index, field.key, event.target.value)} />
                )}
              </label>
            ))}
          </div>
          <div className="content-list-row-actions">
            <button type="button" onClick={() => move(index, -1)} disabled={index === 0} aria-label="Move up">↑</button>
            <button type="button" onClick={() => move(index, 1)} disabled={index === items.length - 1} aria-label="Move down">↓</button>
            <button type="button" className="danger" onClick={() => removeItem(index)}>Remove</button>
          </div>
        </div>
      ))}
      <button type="button" className="content-list-save" onClick={onSave} disabled={saving}>{saving ? "Saving…" : "Save changes"}</button>
    </div>
  );
}
