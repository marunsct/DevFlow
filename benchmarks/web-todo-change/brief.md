# Change Brief: To-Do List App - clear completed, a count left and description edits

## Overview
The to-do list app in this repository is in use. Add a way to clear every
completed task at once, a count of the tasks not yet done, and editing of a
task's description. Everything the app does today keeps working exactly as it
does: the same fields, buttons and labels, and the same saved tasks across a
page refresh.

## Requirements
1. **Features**:
   - Clear every completed task with one button
   - Show how many tasks are not done yet
   - Edit a task's description as well as its title
2. **Compatibility**: tasks saved before the change still load and show as they do today.

## Interface
- A button named "Clear completed" deletes every completed task; tasks not done stay. It works the same whichever filter (All, Active or Completed) is shown, and the deletion is kept across a page refresh.
- The page shows the number of tasks not done as the text `<n> left` (for example `2 left`, `0 left`), outside the list items. It counts every task whatever filter is shown, and it is right as soon as the page loads, after every add, mark, edit, delete and clear.
- The "Edit" button of a task now also shows a text area labelled "Edit description" holding the task's current description. The "Save" button saves the title in "Edit title" and the description in "Edit description" together; an empty description is allowed. The rule for the title is unchanged.
- The change is made in this repository where the code is now. Every other field, button, label and behaviour is as it is in the repository today.

## Technical Constraints
- The existing code base: plain HTML/CSS/JavaScript, no external dependencies
- Data stays in the browser's local storage
- Maximum 500 lines of code

## Acceptance Criteria
- Completed tasks can be cleared at once, and only they are cleared
- The count of tasks left is always right
- A task's description can be changed and the change is kept across a page refresh
- Every existing behaviour of the app is unchanged
