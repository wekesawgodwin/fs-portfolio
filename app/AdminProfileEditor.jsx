"use client";

import { useCallback, useEffect, useState } from "react";
import { adminHeaders, apiRequest } from "./apiClient";
import AdminListEditor from "./AdminListEditor";

const PROFILE_FIELDS = [
  { key: "name", label: "Name" },
  { key: "role", label: "Role" },
  { key: "location", label: "Location" },
  { key: "email", label: "Email" },
  { key: "availability", label: "Availability" },
  { key: "headline", label: "Headline" },
  { key: "years_engineering", label: "Years engineering" },
  { key: "projects_shipped", label: "Projects shipped" },
  { key: "technologies", label: "Technologies used" },
];

const PRINCIPLE_FIELDS = [
  { key: "number", label: "Number" },
  { key: "title", label: "Title" },
  { key: "text", label: "Text", type: "textarea" },
];

const SOCIAL_FIELDS = [
  { key: "label", label: "Label" },
  { key: "url", label: "URL" },
];

export default function AdminProfileEditor({ token, onNotice }) {
  const [profile, setProfile] = useState(null);
  const [principles, setPrinciples] = useState([]);
  const [socials, setSocials] = useState([]);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPrinciples, setSavingPrinciples] = useState(false);
  const [savingSocials, setSavingSocials] = useState(false);

  const load = useCallback(async () => {
    try {
      const headers = adminHeaders(token);
      const [profileData, principlesData, socialsData] = await Promise.all([
        apiRequest("/api/v1/admin/profile", { headers }),
        apiRequest("/api/v1/admin/principles", { headers }),
        apiRequest("/api/v1/admin/socials", { headers }),
      ]);
      setProfile(profileData);
      setPrinciples(principlesData.items || []);
      setSocials(socialsData.items || []);
    } catch (error) {
      onNotice(error.message);
    }
  }, [token, onNotice]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  function updateProfileField(key, value) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  async function saveProfile(event) {
    event.preventDefault();
    setSavingProfile(true);
    try {
      const saved = await apiRequest("/api/v1/admin/profile", {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify(profile),
      });
      setProfile(saved);
      onNotice("Profile saved.");
    } catch (error) { onNotice(error.message); }
    finally { setSavingProfile(false); }
  }

  async function savePrinciples() {
    setSavingPrinciples(true);
    try {
      const saved = await apiRequest("/api/v1/admin/principles", {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ items: principles }),
      });
      setPrinciples(saved.items || []);
      onNotice("Principles saved.");
    } catch (error) { onNotice(error.message); }
    finally { setSavingPrinciples(false); }
  }

  async function saveSocials() {
    setSavingSocials(true);
    try {
      const saved = await apiRequest("/api/v1/admin/socials", {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ items: socials }),
      });
      setSocials(saved.items || []);
      onNotice("Social links saved.");
    } catch (error) { onNotice(error.message); }
    finally { setSavingSocials(false); }
  }

  if (!profile) return <section className="admin-view"><div className="admin-empty">Loading…</div></section>;

  return (
    <section className="admin-view">
      <div className="list-heading"><div><p>SITE CONTENT / PROFILE</p><h1>About you.</h1></div></div>

      <form className="content-form" onSubmit={saveProfile}>
        <div className="editor-meta-grid content-form-grid">
          {PROFILE_FIELDS.map((field) => (
            <label key={field.key}>{field.label}<input value={profile[field.key] || ""} onChange={(event) => updateProfileField(field.key, event.target.value)} /></label>
          ))}
        </div>
        <label className="excerpt-label">Headline summary (hero paragraph)<textarea rows={3} value={profile.summary || ""} onChange={(event) => updateProfileField("summary", event.target.value)} /></label>
        <label className="excerpt-label">About statement (short bio quote)<textarea rows={4} value={profile.short_bio || ""} onChange={(event) => updateProfileField("short_bio", event.target.value)} /></label>
        <button type="submit" disabled={savingProfile}>{savingProfile ? "Saving…" : "Save profile"}</button>
      </form>

      <AdminListEditor
        title="Principles"
        hint="Shown in the About section."
        items={principles}
        onChange={setPrinciples}
        fields={PRINCIPLE_FIELDS}
        onSave={savePrinciples}
        saving={savingPrinciples}
      />

      <AdminListEditor
        title="Social links"
        hint="Shown in the header, hero, and footer."
        items={socials}
        onChange={setSocials}
        fields={SOCIAL_FIELDS}
        onSave={saveSocials}
        saving={savingSocials}
      />
    </section>
  );
}
