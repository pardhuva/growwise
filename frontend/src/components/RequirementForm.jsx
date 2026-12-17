import { useId, useState } from "react";
import { getApiErrorMessage } from "../utils/errorMessages";

const EMPTY = { text: "", kind: "skill", importance: "required" };

function SkillPicker({ id, skills, selectedIds, onChange }) {
  const selected = selectedIds.map((id) => skills.find((s) => s.id === id));
  const available = skills.filter((skill) => !selectedIds.includes(skill.id));

  return (
    <div className="form-field">
      <label htmlFor={id}>Linked Skills</label>
      {selected.length > 0 ? (
        <ul className="chip-list" aria-label="Linked skills">
          {selected.filter(Boolean).map((skill) => (
            <li key={skill.id} className="badge">
              {skill.name}{" "}
              <button
                type="button"
                className="chip-remove"
                aria-label={`Remove ${skill.name}`}
                onClick={() => onChange(selectedIds.filter((i) => i !== skill.id))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="field-hint">
          No skills linked. This requirement will show as not covered by Growwise.
        </p>
      )}
      <select
        id={id}
        value=""
        onChange={(event) =>
          onChange([...selectedIds, Number(event.target.value)])
        }
      >
        <option value="">Link a skill...</option>
        {available.map((skill) => (
          <option key={skill.id} value={skill.id}>
            {skill.name}
          </option>
        ))}
      </select>
    </div>
  );
}

/**
 * Add a requirement, or edit `requirement`. A `draft` fills in a new one, for
 * the student to check first. New ones are sent without skills, so the server
 * links the skills named in the text.
 */
export default function RequirementForm({
  requirement,
  draft,
  skills,
  onSave,
  onCancel,
}) {
  const formId = useId();
  const isEditing = Boolean(requirement);
  const [values, setValues] = useState(() =>
    requirement
      ? {
          text: requirement.text,
          kind: requirement.kind,
          importance: requirement.importance,
        }
      : (draft ?? EMPTY)
  );
  const [skillIds, setSkillIds] = useState(
    () => requirement?.skills.map((skill) => skill.skill_id) ?? []
  );
  const [skillMatch, setSkillMatch] = useState(requirement?.skill_match ?? "all");
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const isQualification = values.kind === "qualification";

  const handleChange = (event) =>
    setValues((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!values.text.trim()) {
      setErrorMessage("Enter what the job asks for.");
      return;
    }
    setIsSaving(true);
    setErrorMessage("");
    try {
      await onSave({
        ...values,
        text: values.text.trim(),
        ...(isEditing && {
          skill_match: skillMatch,
          skill_ids: isQualification ? [] : skillIds,
        }),
      });
      if (!isEditing && !draft) setValues((current) => ({ ...current, text: "" }));
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Could not save this requirement.")
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="stack-form requirement-form"
      aria-label={
        isEditing
          ? "Edit requirement"
          : draft
            ? "Check and add requirement"
            : "Add requirement"
      }
      noValidate
    >
      <div className="form-field">
        <label htmlFor={`${formId}-text`}>Requirement</label>
        <input
          id={`${formId}-text`}
          name="text"
          type="text"
          maxLength={300}
          placeholder="For example: Experience with Python and FastAPI"
          value={values.text}
          autoFocus={Boolean(isEditing || draft)}
          aria-describedby={errorMessage ? `${formId}-error` : undefined}
          aria-invalid={Boolean(errorMessage)}
          onChange={handleChange}
        />
        {!isEditing && (
          <p className="field-hint">
            Add one requirement at a time. Skills named in the text are linked for
            you, and you can change them afterwards.
          </p>
        )}
      </div>
      <div className="form-row">
        <div className="form-field">
          <label htmlFor={`${formId}-kind`}>Type</label>
          <select
            id={`${formId}-kind`}
            name="kind"
            value={values.kind}
            onChange={handleChange}
          >
            <option value="skill">Skill</option>
            <option value="responsibility">Responsibility</option>
            <option value="qualification">Qualification or experience</option>
          </select>
        </div>
        <div className="form-field">
          <label htmlFor={`${formId}-importance`}>Importance</label>
          <select
            id={`${formId}-importance`}
            name="importance"
            value={values.importance}
            onChange={handleChange}
          >
            <option value="required">Required</option>
            <option value="preferred">Preferred</option>
          </select>
        </div>
      </div>

      {isEditing && !isQualification && (
        <>
          <SkillPicker
            id={`${formId}-skill`}
            skills={skills}
            selectedIds={skillIds}
            onChange={setSkillIds}
          />
          {skillIds.length > 1 && (
            <div className="form-field">
              <label htmlFor={`${formId}-match`}>How many are needed?</label>
              <select
                id={`${formId}-match`}
                value={skillMatch}
                onChange={(event) => setSkillMatch(event.target.value)}
              >
                <option value="all">All of these skills</option>
                <option value="any">Any one of these skills</option>
              </select>
            </div>
          )}
        </>
      )}

      {errorMessage && (
        <p id={`${formId}-error`} className="banner banner-error" role="alert">
          {errorMessage}
        </p>
      )}
      <div className="button-row">
        <button type="submit" className="btn-primary" disabled={isSaving}>
          {isSaving ? "Saving..." : isEditing ? "Save Requirement" : "Add"}
        </button>
        {onCancel && (
          <button
            type="button"
            className="btn-secondary"
            disabled={isSaving}
            onClick={onCancel}
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
