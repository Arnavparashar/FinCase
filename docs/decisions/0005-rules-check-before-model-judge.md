# 0005: A code check runs before any model judges a note

**Status:** accepted

**Decision.** Citations and numbers are checked by code. A reviewer agent then reads the
note. An LLM judge is used only in evaluation, as a second measurement.

**Why.** Code is free, repeatable and cannot be talked round by text in the evidence.

**Consequences.** Correct statements with a wrong citation or a rounded number are rejected.
Invented non-numeric facts depend on the reviewer, which the planted-error test measures.
