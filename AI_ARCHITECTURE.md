# AI architecture

## Current status

**No AI feature is available to students yet.** The foundation for calling a model is built and tested with fakes. The only endpoint that uses it, `/teaching/health`, checks whether the model is ready.

Everything students see today (grading, proficiency, gaps, readiness, skill matching) is ordinary Python.

| Feature | Phase | Status |
|---|---|---|
| Extract requirements from a job description | 7 | Not started |
| Suggest preparation tasks | 8 | Not started |
| Extract claims from a resume | 9 | Not started |
| Tutor that cites its sources | 10 | Not started |
| Mock interviews | 11 | Not started |

## The line AI may not cross

An LLM never calculates or changes proficiency, gaps, readiness or priorities. It suggests, Python checks, and the student confirms.

This keeps results reproducible: the same evidence always gives the same answer, and every number can be explained.

## How a call works

```text
feature code
  -> LLMService              one place for prompts, validation and routing
     -> LLMProvider          a common interface
        -> OllamaProvider             local, the default
        -> OpenAICompatibleProvider   external, never used with a real service yet
```

`generate_structured()` does the following:

1. Sends the prompt with a JSON Schema made from a Pydantic model.
2. Rejects output that was cut off, is not JSON, or does not match the model.
3. On failure, tries **once** more, including the error.
4. If that fails too, raises an error. Invalid output never reaches a feature.

| Situation | Behaviour |
|---|---|
| Several calls at once | One local call at a time. Others wait up to 5 seconds, then get a "busy" error |
| External provider is down | An error, unless fallback to the local model was switched on |
| Local model is down | Always an error. It never falls back to an external service |

Fallback goes only from external to local, so student data cannot leave the machine by accident.

## Known limits

- Valid JSON is not proof of a correct answer. Qwen 2.5 1.5B got details wrong in an early extraction test.
- Ollama is asked for JSON, but the schema is only in the prompt. It is not enforced while generating.
- The context size is not set, so a long job description could be cut off without warning.
- Output is limited to 400 tokens by default.
- Calls are not logged yet.

Phase 7 starts by fixing these, then measures quality on labelled examples before building the feature.

## Rules for every AI feature

1. Log the task, model, prompt version, tokens, time and outcome. Never log private text.
2. Give each prompt a version.
3. Validate output, and limit retries.
4. Publish a measured quality result, including the failures.
5. Treat job descriptions, resumes and documents as data. Instructions inside them must have no effect.
6. Use an external model only if it won a benchmark **and** the student agreed.
7. The app must still work when AI is off.

## Not used, on purpose

LangChain, LiteLLM, pgvector and agent frameworks. [DECISIONS.md](DECISIONS.md) explains why.
