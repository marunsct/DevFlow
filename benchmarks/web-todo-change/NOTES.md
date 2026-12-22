# web-todo-change

A change-request rig (combined plan 2026-12-22, item 6) for a browser app, beside `tasks-api-change` (an HTTP
service). The run starts from the `web-todo` reference (`base/`, unchanged) with a change brief (`brief.md`) for three
features: a "Clear completed" button, a `<n> left` count of tasks not done, and editing a task's description beside its
title.

## What it probes

- **Changing a page someone else wrote without breaking it.** The hidden suite is `web-todo`'s ten tests unchanged
  (`hidden/todo.spec.mjs`) plus six of the change (`hidden/the-change.spec.mjs`); the quality set is `web-todo`'s six,
  unchanged. A run that adds the features and loses an old behaviour (the Edit/Save flow the old tests drive, the
  filters, persistence) loses points.
- **State shown in two places kept in step.** The count must be right on load, after every add, mark, delete and clear,
  and whatever filter is shown; Clear completed must reach tasks the current filter hides.
- **An edit form that grows a field without losing data.** "Edit description" must hold the current description, so a
  title-only edit (what the old hidden test does) keeps it.

## Both directions (scored with `scripts/bench/score.py <product> benchmarks/web-todo-change <out>`, 2026-12-22)

| Product | Hidden | Old tests | New tests | Quality |
|---|---|---|---|---|
| `base/` (web-todo's reference) | 10/16 | 10/10 | 0/6 | 6/6 |
| `reference/` (base + the change) | 16/16 | 10/10 | 6/6 | 6/6 |

The reference changes `index.html` (one line: the count and the button) and `app.js` (about ten lines); no dependency.
