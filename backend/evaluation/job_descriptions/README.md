# Labelled job descriptions

Made-up job posts for measuring requirement extraction. They were **written and labelled with AI help**, not collected from real sites, so results on them are an early signal. Adding real posts, labelled by a person, would make the measurement stronger.

- `dev-*.txt`: used while improving the prompt and rules.
- `test-*.txt`: used only to measure. Do not tune against them.

Each line starts with a label, and the rest is the post's text:

| Label | Meaning |
|---|---|
| `SR`, `SP` | Skill, required or preferred |
| `RR`, `RP` | Responsibility |
| `QR`, `QP` | Qualification or experience |
| `--` | Not a requirement |

`+SR` continues the same paragraph, so it joins the previous text with a space.
