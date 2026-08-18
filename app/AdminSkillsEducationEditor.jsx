"use client";

import { useCallback, useEffect, useState } from "react";
import { adminHeaders, apiRequest } from "./apiClient";
import AdminListEditor from "./AdminListEditor";

const SKILL_GROUP_FIELDS = [
  { key: "title", label: "Title" },
  { key: "caption", label: "Caption" },
  { key: "skills", label: "Skills", type: "tags" },
];

const EDUCATION_FIELDS = [
  { key: "period", label: "Period" },
  { key: "qualification", label: "Qualification" },
  { key: "institution", label: "Institution" },
  { key: "detail", label: "Detail", type: "textarea" },
];

export default function AdminSkillsEducationEditor({ token, onNotice }) {
  const [skillGroups, setSkillGroups] = useState([]);
  const [education, setEducation] = useState([]);
  const [savingSkills, setSavingSkills] = useState(false);
  const [savingEducation, setSavingEducation] = useState(false);

  const load = useCallback(async () => {
    try {
      const headers = adminHeaders(token);
      const [skillsData, educationData] = await Promise.all([
        apiRequest("/api/v1/admin/skill-groups", { headers }),
        apiRequest("/api/v1/admin/education", { headers }),
      ]);
      setSkillGroups(skillsData.items || []);
      setEducation(educationData.items || []);
    } catch (error) { onNotice(error.message); }
  }, [token, onNotice]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function saveSkillGroups() {
    setSavingSkills(true);
    try {
      const saved = await apiRequest("/api/v1/admin/skill-groups", {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ items: skillGroups }),
      });
      setSkillGroups(saved.items || []);
      onNotice("Skill groups saved.");
    } catch (error) { onNotice(error.message); }
    finally { setSavingSkills(false); }
  }

  async function saveEducation() {
    setSavingEducation(true);
    try {
      const saved = await apiRequest("/api/v1/admin/education", {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ items: education }),
      });
      setEducation(saved.items || []);
      onNotice("Education saved.");
    } catch (error) { onNotice(error.message); }
    finally { setSavingEducation(false); }
  }

  return (
    <section className="admin-view">
      <div className="list-heading"><div><p>SITE CONTENT / SKILLS</p><h1>Capabilities &amp; education.</h1></div></div>

      <AdminListEditor
        title="Skill groups"
        items={skillGroups}
        onChange={setSkillGroups}
        fields={SKILL_GROUP_FIELDS}
        onSave={saveSkillGroups}
        saving={savingSkills}
      />

      <AdminListEditor
        title="Education"
        items={education}
        onChange={setEducation}
        fields={EDUCATION_FIELDS}
        onSave={saveEducation}
        saving={savingEducation}
      />
    </section>
  );
}
