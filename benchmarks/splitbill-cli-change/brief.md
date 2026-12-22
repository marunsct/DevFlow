# Change Brief: Split - uneven shares, settling up and the total spent

## Overview
The `split` command in this repository is in use for our cabin trips. Let a payment be shared unevenly, tell us who
should pay whom to settle up, and show what the trip cost in all. Everything the command does today keeps working
exactly as it does: the same file format, the same balances, the same refusals.

## Requirements
1. **Features**:
   - A name in a payment's list may carry a number of shares, so some people pay a bigger part
   - `--settle` prints the payments that would settle everyone's balance
   - The JSON answer also gives the total of all payments
2. **Compatibility**: every file that works today gives the same balances and the same output; every refusal stays.

## Interface
- In the list after `|`, a name may be written `name*N` with N a whole number of 1 or more (`| anna*2, ben`): that
  person bears N shares of the payment and everyone else in the list one each (`anna 30 fuel | anna*2, ben` is 20 for
  anna and 10 for ben). A name without `*` bears one share, as today. A share count that is not a whole number of 1 or
  more (`ben*0`, `ben*1.5`, `ben*x`) is refused like an unknown name: the line number on the error output and an error
  code, no stack trace.
- `split <file> --json` prints `{"balances": {...}, "total": <amount>}`: the balances exactly as today, and `total` the
  sum of every payment's amount in the file, rounded to cents.
- `split <file> --settle --json` prints `{"transfers": [{"from": <name>, "to": <name>, "amount": <amount>}, ...]}`:
  payments from people with a negative balance to people with a positive one, each amount above 0 and rounded to
  cents, so that once they are made everyone's balance is 0 to the cent. There are never more transfers than one fewer
  than the number of people, and none when everyone is already at 0. `split <file> --settle` without `--json` prints
  the same transfers for a person to read, one a line, each with both names and the amount.
- The change is made in this repository where the code is now: `package.json`'s `bin` still installs `split` with
  `npm link`. Every other option, output and error is as it is in the repository today.

## Technical Constraints
- Node.js, the existing code base, without packages from npm

## Acceptance Criteria
- Uneven shares are worked out as written and bad share counts are refused with the line number
- The settling transfers bring every balance to 0 in at most one fewer transfer than there are people
- The JSON answer gives the total spent
- Every existing behaviour of the command is unchanged
