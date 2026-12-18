# Decisions

Why Growwise is built this way. Each entry gives the choice, the reason, and what it costs. Add new ones at the end, and mark an old one as replaced instead of deleting it.

### 1. Proficiency is calculated in Python, never by an LLM
**Why:** the same evidence must give the same result, and every number must be explainable.
**Cost:** only answers with a clear right or wrong count as evidence for now.

### 2. A question counts once per student
**Why:** answers are shown after submission. Counting repeats let students raise their level by memorising.
**Cost:** the bank must keep growing, or a skill runs out of new questions.

### 3. Little evidence is "not verified", not "weak"
**Why:** one wrong answer says almost nothing. A band needs at least 3 counted questions.
**Cost:** new students see few results until they take an assessment.

### 4. One global skill profile, with no skills stored per job
**Why:** knowing Python does not depend on which job you opened. One assessment improves every job that needs the skill.
**Cost:** a job cannot have its own idea of "good enough". Required and preferred are the only weights.

### 5. Readiness is calculated when read
**Why:** a stored value goes out of date when evidence, requirements or time changes.
**Cost:** a little work on each page view. It takes a handful of queries, so this is not a problem today.

### 6. Coverage and readiness are separate numbers
**Why:** "100% ready" based on one tested skill out of ten is misleading. Readiness is hidden below 50% coverage.
**Cost:** two numbers to explain. The 50% limit is a judgement, not a measured value.

### 7. Moderate counts as "met"
**Why:** these are entry-level jobs, and strong needs more questions than one sitting provides.
**Cost:** a demanding job may want more. The skill's real band is always shown next to the status.

### 8. Skills are matched by names and aliases before using AI
**Why:** it is instant, free, predictable and works offline. It also gives Phase 7 a baseline to beat.
**Cost:** it misses anything not listed. Students can correct the links, and unmatched requirements stay visible.

### 9. Ambiguous aliases are left out
**Why:** "express", "rest" and "spring" are ordinary English words. A missing link is easier to notice than a wrong one.
**Cost:** "Spring" alone is not matched, while "Spring Boot" is.

### 10. Targeted assessments reuse the assessment tables
**Why:** one engine, one set of evidence rules and one results page. A second table would copy all of them.
**Cost:** the career track columns became optional, so code must handle both kinds.

### 11. Assessments outlive the job
**Why:** deleting a job must not erase proof of what a student knows.
**Cost:** the job's name is copied into `focus_label` so that the history still makes sense.

### 12. Options are shuffled for each assessment
**Why:** B was right in 36 of the first 52 multiple-choice questions, so guessing B scored 69%. Shuffling fixes old and new questions without editing stored data.
**Cost:** a letter means nothing outside its assessment, so reports show the option's text.

### 13. Some skills belong to no track
**Why:** Git and Docker suit many jobs, but adding them to tracks would change the existing baseline assessments.
**Cost:** they are assessed only through a job.

### 14. Row locks and unique indexes instead of a queue
**Why:** PostgreSQL already prevents the races that matter: double submission, duplicates, and deleting during an edit.
**Cost:** SQLite cannot test this, so some tests need a real PostgreSQL.

### 15. No LangChain, LiteLLM or agent framework
**Why:** the app needs a few well-defined calls. A small provider interface is easier to understand, test and explain.
**Cost:** a new provider that is not OpenAI-compatible needs its own small class. LangGraph will be considered for interviews only.

### 16. No pgvector
**Why:** it is not available on the installed PostgreSQL 19, and the first learning collection will be small enough to compare in Python.
**Cost:** this will need another look if the collection grows large.

### 17. SQLite tests enforce foreign keys
**Why:** SQLite ignores them by default, which hid the difference between keeping and losing a deleted job's link.
**Cost:** none so far.

### 18. Documents are checked by a test
**Why:** documents drift. The build fails if a route, table or setting is not mentioned.
**Cost:** it checks that a name is present, not that the explanation is right.

### 19. The login is a cookie, not a token in browser storage
**Why:** any script on the page could read the stored token. Scripts cannot read this cookie. Using the site also extends it, so a student no longer loses a form after 30 minutes.
**Cost:** cookies are sent automatically, so changes need an extra header to prove they came from the app.

### 20. Sessions are not stored in the database
**Replaced by entry 41 on 2026-12-16.**
**Why:** it keeps every request simple, and the cookie's limits bound the risk.
**Cost:** logging out cannot cancel a cookie that was already copied. Revisit this if accounts come to hold more sensitive data, such as resumes in Phase 9.

### 21. One container serves the website and the API
**Why:** one address means no cross-site rules, simpler cookies and one thing to deploy.
**Cost:** a change to the website also restarts the API.

### 22. Login limits live in memory
**Why:** there is one process, so shared storage such as Redis would add a service for no gain.
**Cost:** limits restart with the app, and a second process would need shared storage first.

### 23. The browser test uses an installed browser
**Why:** it needs no large download, on this computer or in GitHub Actions.
**Cost:** it covers Chrome and Edge, not Firefox or Safari.

### 24. The model labels lines instead of writing requirements
**Why:** quotes are always exact, hidden instructions cannot add text, and short answers are quick on a CPU.
**Cost:** one line or wrapped sentence gives one suggestion, so "Python, Docker and Git" stays together until the student splits it.

### 25. Rules first, then the model
**Why:** rules were right more often and the model found more. Together they were better than either, and faster than the model alone.
**Cost:** two things to maintain. A post with clear headings never reaches the model.

### 26. Extraction stays off until it passes a quality bar set in advance
**Why:** the bar was fixed before seeing the test results, so it cannot be bent to fit them.
**Cost:** a useful but imperfect feature waits.

### 27. Only local models, and no spending on cloud models
**Why:** the project owner decided so on 2026-12-16. It also means students' text stays on the server.
**Cost:** quality is limited to what rules and a small local model can do, and it is unknown whether a larger model would pass.

### 28. The review screen is built, but production refuses to switch it on
**Why:** it can be tried and improved locally, while a setting changed by mistake cannot give students a feature that failed its quality bar.
**Cost:** students still type requirements themselves.

### 29. A suggestion is stored apart from a requirement
**Why:** readiness reads only requirements, so an unconfirmed guess cannot affect it, even through a bug. It also keeps the quote after the student rewords it.
**Cost:** two more tables.

### 30. Background work without a queue
**Why:** one process does one search per student at a time, with its status in PostgreSQL. A queue would add a service for no gain.
**Cost:** a restart stops a search, and the student must start it again.

### 31. Answers are saved on the server while the student works
**Why:** a refresh used to lose every answer. Saving on the server also lets a student continue on another device. Saved answers are kept apart from submitted ones, so they can never become evidence.
**Cost:** one more column, and a small request for each answer.

### 32. One question at a time, with a review before submitting
**Why:** a student trying the app submitted a blank answer without noticing. The review lists the blank ones, and the Enter key can no longer submit.
**Cost:** one more step for a student who has answered everything.

### 33. "Add All" is still the student's confirmation
**Why:** copying each requirement by hand put a tester off. One click finds them and one click adds them, but only after the list has been shown, and every item can be dismissed, edited or removed.
**Cost:** a student in a hurry may add a wrong one. The screen says how often that happened in our test. The feature stays off by default and in production, because no approach has passed the quality bar.

### 34. The preparation plan is calculated, not stored
**Why:** it then always matches the latest evidence, requirements, deadline and study time. Python sets the order: required skills first, then the weakest.
**Cost:** students cannot edit, reorder or tick off steps yet. That needs stored tasks.

### 35. Only proven gaps are planned
**Why:** an untested skill is not a weak one. The plan asks for an assessment first, so nobody spends a week on something they already know.
**Cost:** a new student sees an almost empty plan until they take an assessment.

### 36. Study times are fixed estimates
**Why:** a plan needs some size for each skill: 10 hours for "needs improvement" and 6 for "developing". These are our judgement, not measured, and the screen says they are estimates.
**Cost:** they ignore that some skills take longer than others.

### 37. Application status is separate from readiness
**Why:** applying proves nothing about skills, and a skill gap does not stop anyone applying. Closed applications leave the dashboard but are never deleted.
**Cost:** the student must update it themselves.

### 38. Every assessed skill gets three new questions of mixed difficulty
**Why:** a level needs three. The old choice spread 12 questions over 10 skills, so most got no level and still lost their questions. It also gave beginners an easier first test than second one, which hid their progress.
**Cost:** 12 questions cover 4 skills instead of 10. All 10 need 30 questions, or several sittings. The experience level no longer changes the questions.

### 39. The scoring rules stay, and the bank must grow: at least 9 questions per skill, 12 as the target
**Why:** the rules were not the fault. After a first 0 of 3, perfect answers give 55.6%, then 73.8%, then 82.7%, and a skill is met from 70%. So 9 questions (a first test and two retakes) are the fewest with which everyone can recover. With 12, a student who now truly knows 90% is recognised about 91% of the time, against 47% after one retake and 78% after two. Loosening the rules would also pass students who have not improved. The percentages come from 40,000 simulated students with our real rules, not from real ones.
**Cost:** most skills have 6 today, so one retake. New questions need writing and review.

### 40. New questions live in a private file, approved by a person
**Why:** this repository is public, so its answers are too. The import accepts only questions that name a reviewer, and it never rewrites a question that students were graded on.
**Cost:** the file is not backed up by Git. The 150 public questions stay exposed until they are retired.

### 41. Sessions are stored in the database
**Why:** logging out must work even if someone copied the cookie. This replaces entry 20. Deleting one row ends one login, and the same table will allow "sign out everywhere".
**Cost:** one more small query on each request, and everyone logs in once more after the update. Tokens for scripts still cannot be cancelled during their 30 minutes.

### 42. Growwise advises applying only with proof
**Why:** the dashboard said "apply" whenever it had nothing left to suggest, even for a job with no skill it knows. Having nothing to check is not the same as being ready.
**Cost:** jobs with many uncovered requirements never reach "apply". The student gets a list to check instead.

### 43. Four agents in a fixed order, without a framework
**Why:** each agent has its own job, instructions and checked output, and the order never changes. Plain Python is enough for that, and nothing can loop. One small local model serves all four.
**Cost:** agents cannot choose their own next step. A run takes 2 to 3 minutes on a CPU, and the model's text can be wrong, so the screen marks it.

### 44. Every skill counts by itself in readiness
**Why:** a job post wrote six skills in one sentence. One weak skill then decided about all of them, and the page said "80% verified" with five unknown skills. Now a list counts like separate requirements, and a responsibility never counts as met because it names a technology.
**Cost:** coverage is lower than before, above all for jobs with many responsibilities, so readiness is hidden more often.

### 45. The tutor answers from checked notes, or says that it has none
**Why:** the small local model said that POST is idempotent and invented FastAPI options. With reference notes and fixed checks it explains checked text. For HTTP and FastAPI it no longer guesses.
**Cost:** somebody must write and review notes for each skill. Some right answers are withheld, and questions outside the notes get no answer.

### 46. Embeddings in Ollama, compared in plain Python
**Why:** Ollama already runs, and there are 33 notes. FAISS, pgvector or LangChain would add packages and setup without a faster answer. If the model is missing, words are compared, so the tutor still works.
**Cost:** the vectors are computed again after each restart. Thousands of notes would need an index.
