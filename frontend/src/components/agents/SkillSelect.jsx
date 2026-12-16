export default function SkillSelect({ id, label, skills, value, onChange }) {
  return (
    <div className="form-field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      >
        {skills.map((skill) => (
          <option key={skill.skill_id} value={skill.skill_id}>
            {skill.name}
          </option>
        ))}
      </select>
    </div>
  );
}
