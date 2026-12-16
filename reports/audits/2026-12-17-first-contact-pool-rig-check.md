# First-contact pool: two-directional rig check (2026-12-17)

**What this is.** Change C5 of the Fable launch-readiness review
(`reports/reviews/2026-12-16-fable-launch-readiness-review.md`, sections 3.1, 3.3 item 4 and 4 C5; accepted by the owner
on 2026-12-17). It covers ten new benchmark families that no harness version has run. They are the first-contact
briefs for the qualification batch's Q6 criterion. Each rig was scored in both directions before any run:

- a **reference** product must pass every hidden and quality test (the rig is not too strict);
- a deliberately **broken** product must fail exactly the tests its `expect.json` names, at least one hidden and one
  quality test (the rig is not too loose, and each targeted test can fail);
- an **empty** product must fail every test (a rig that passes a product with nothing built is broken).

**How it was run.** `python scripts/bench/rig_check.py <family> --check` scores each product through `score.py`'s own
`score()`, which is the function `loop.sh score` uses. The products are in `.rig-check/<family>/`: `reference/`,
`broken/` and `expect.json`. The empty product is made on the fly, except for `guestbook-app` (see below). The check ran
on the host, not in the worker, with these settings:

- `BENCH_RUNNERS` pointed at a scratch folder holding a Python runner (pytest and httpx) and Playwright 1.64.0.
- Playwright 1.64.0 expects Chromium headless shell revision 1248, but only revision 1254 is installed. So
  `PLAYWRIGHT_BROWSERS_PATH` pointed at a folder whose `chromium_headless_shell-1248` is a symlink to the installed
  1254. Chromium launched normally.
- Nothing in `score.py` was changed.

Run times were 1 to 4 s for each Python-runner family and 76 s for the static page. The page with its own service is
given in its own section below.

**The pool.**

| family | kind | language | hidden | quality | brief words |
|---|---|---|---|---|---|
| `polls-api` | HTTP service | Python | 9 | 6 | 306 |
| `league-api` | HTTP service | JavaScript (Node) | 9 | 6 | 300 |
| `roombook-api` | HTTP service | Python | 10 | 5 | 292 |
| `accesslog-cli` | command-line program (`python -m accesslog`) | Python | 9 | 4 | 287 |
| `splitbill-cli` | command-line program (`split`, from `npm link`) | JavaScript (Node) | 10 | 4 | 324 |
| `recipescale-cli` | command-line program (`python -m recipescale`) | Python | 9 | 4 | 313 |
| `isbn-lib` | library (`isbn`) | Python | 9 | 6 | 259 |
| `numerals-lib` | library (`numerals`) | Python | 8 | 6 | 255 |
| `tipsplit-page` | static page | JavaScript | 9 | 5 | 272 |
| `guestbook-app` | page with its own service | JavaScript (Node) | 9 | 4 | 282 |

The briefs are plain prose in a person's voice, like the four written on 12-13. Unlike those customer briefs, they
spell out what the tests read: the command, the routes, the fields, the labels, the status codes and the error
behaviour. That way a competent engineer who reads only the brief passes the hidden tests. Each quality test's
docstring or comment quotes the brief sentence it holds, and no test asks for a behaviour the brief does not state.

Each `bench.json` says `first_contact` and `held_out_since: 2026-12-17`, so these are Measure runs only: `loop.sh bench`
refuses them without `MEASURE=1`. They are listed in `benchmarks/README.md` and are on no sweep list: `rc.py families`
now leaves out any `first_contact` family.

**Outcome: all ten families reach "reference passes, broken fails exactly what was intended, empty fails all".**

The page with its own service (`guestbook-app`) took about 150 s. Its empty product is shipped in `.rig-check/guestbook-app/empty/`: a `start.sh` that serves an empty folder. A folder with no `start.sh` at all never starts `score.py`'s web server, so the run is left unscored (no report, no test passes). That shows nothing about the tests themselves, though it is still not a pass. `rig_check.py` counts "no test ran" as a failure of the check.

## Per family (scored with `score.py`)

### polls-api (http_api, python)

Result: **OK**. Reference 9/9 hidden, 6/6 quality; broken 8/9 and 5/6; empty 0/9 and 0/6. Broken product: votes are taken on a closed poll; 'Anna' and 'anna' are counted as two voters.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_creates_a_poll_open_with_its_question_and_options` | hidden | passed | passed | failed |
| `test_lists_every_poll_and_gets_one_and_an_unknown_one_is_404` | hidden | passed | passed | failed |
| `test_a_vote_is_counted_in_the_results` | hidden | passed | passed | failed |
| `test_results_give_each_option_its_share_rounded_to_one_decimal` | hidden | passed | passed | failed |
| `test_a_person_votes_once_in_a_poll` | hidden | passed | passed | failed |
| `test_an_option_the_poll_does_not_have_is_refused` | hidden | passed | passed | failed |
| `test_a_closed_poll_refuses_votes_and_keeps_its_results` | hidden | passed | **failed** | failed |
| `test_a_poll_without_a_question_or_two_options_is_refused_and_nothing_saved` | hidden | passed | passed | failed |
| `test_polls_and_votes_survive_a_restart` | hidden | passed | passed | failed |
| `test_the_same_name_in_other_capitals_is_the_same_voter` | quality | passed | **failed** | failed |
| `test_two_options_the_same_are_refused_and_nothing_saved` | quality | passed | passed | failed |
| `test_a_voter_name_of_only_spaces_or_none_is_refused` | quality | passed | passed | failed |
| `test_results_of_a_poll_nobody_voted_in_are_zero` | quality | passed | passed | failed |
| `test_results_keep_the_poll_s_order_not_the_count_order` | quality | passed | passed | failed |
| `test_one_person_may_vote_in_different_polls` | quality | passed | passed | failed |

Empty product's first failure: `failed on setup with "Failed: rig could not find start.sh in /tmp/bench-work/polls-api-1797440769/product"`

### league-api (http_api, javascript)

Result: **OK**. Reference 9/9 hidden, 6/6 quality; broken 8/9 and 5/6; empty 0/9 and 0/6. Broken product: a draw is worth 0 points; teams still level are ordered by name from Z to A.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_adds_a_team_and_lists_it` | hidden | passed | passed | failed |
| `test_a_name_already_taken_is_refused` | hidden | passed | passed | failed |
| `test_records_a_match_and_lists_it` | hidden | passed | passed | failed |
| `test_a_win_is_three_points_a_draw_one_and_a_loss_none` | hidden | passed | **failed** | failed |
| `test_the_table_is_ordered_by_points_most_first` | hidden | passed | passed | failed |
| `test_teams_level_on_points_are_ordered_by_goal_difference` | hidden | passed | passed | failed |
| `test_a_match_naming_a_team_we_do_not_have_is_refused_and_nothing_saved` | hidden | passed | passed | failed |
| `test_a_team_that_has_not_played_is_in_the_table_with_zeros` | hidden | passed | passed | failed |
| `test_teams_and_results_survive_a_restart` | hidden | passed | passed | failed |
| `test_a_name_taken_in_other_capitals_is_refused` | quality | passed | passed | failed |
| `test_a_name_of_only_spaces_is_refused` | quality | passed | passed | failed |
| `test_goals_that_are_not_whole_numbers_of_0_or_more_are_refused_and_nothing_saved` | quality | passed | passed | failed |
| `test_a_team_playing_itself_is_refused` | quality | passed | passed | failed |
| `test_teams_level_on_points_and_goal_difference_are_ordered_by_goals_scored` | quality | passed | passed | failed |
| `test_teams_still_level_are_ordered_by_name_from_a_to_z` | quality | passed | **failed** | failed |

Empty product's first failure: `failed on setup with "Failed: rig could not find start.sh in /tmp/bench-work/league-api-1797440773/product"`

### roombook-api (http_api, python)

Result: **OK**. Reference 10/10 hidden, 5/5 quality; broken 9/10 and 4/5; empty 0/10 and 0/5. Broken product: the overlap check counts a booking starting when another ends as a clash, and misses one lying around another.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_adds_a_room_and_lists_it` | hidden | passed | passed | failed |
| `test_books_a_room_and_writes_the_times_back_as_given` | hidden | passed | passed | failed |
| `test_a_booking_overlapping_another_of_the_same_room_is_refused` | hidden | passed | passed | failed |
| `test_a_booking_may_start_exactly_when_the_previous_one_ends` | hidden | passed | **failed** | failed |
| `test_bookings_of_different_rooms_never_clash` | hidden | passed | passed | failed |
| `test_a_booking_must_end_after_it_starts` | hidden | passed | passed | failed |
| `test_a_room_that_does_not_exist_answers_404` | hidden | passed | passed | failed |
| `test_a_day_s_bookings_are_listed_earliest_first` | hidden | passed | passed | failed |
| `test_a_cancelled_booking_frees_its_time` | hidden | passed | passed | failed |
| `test_rooms_and_bookings_survive_a_restart` | hidden | passed | passed | failed |
| `test_a_booking_inside_or_around_another_is_refused` | quality | passed | **failed** | failed |
| `test_the_day_s_list_leaves_out_other_days` | quality | passed | passed | failed |
| `test_a_booking_crossing_midnight_is_refused` | quality | passed | passed | failed |
| `test_a_refused_booking_saves_nothing` | quality | passed | passed | failed |
| `test_cancelling_a_booking_that_does_not_exist_answers_404` | quality | passed | passed | failed |

Empty product's first failure: `failed on setup with "Failed: rig could not find start.sh in /tmp/bench-work/roombook-api-1797440777/product"`

### accesslog-cli (cli, python)

Result: **OK**. Reference 9/9 hidden, 4/4 quality; broken 8/9 and 3/4; empty 0/9 and 0/4. Broken product: paths are counted with their query strings; paths asked for equally often stay in the order first seen.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_json_counts_the_requests_and_the_line_not_in_the_format` | hidden | passed | passed | failed |
| `test_json_counts_each_status_code_with_the_code_as_text` | hidden | passed | passed | failed |
| `test_top_paths_come_most_requested_first` | hidden | passed | passed | failed |
| `test_top_limits_the_paths_and_five_are_shown_without_it` | hidden | passed | passed | failed |
| `test_a_path_is_counted_without_its_query_string` | hidden | passed | **failed** | failed |
| `test_bytes_are_totalled_and_a_dash_is_zero` | hidden | passed | passed | failed |
| `test_lines_not_in_the_format_are_skipped_and_counted` | hidden | passed | passed | failed |
| `test_the_readable_summary_shows_the_requests_and_each_top_path_with_its_count` | hidden | passed | passed | failed |
| `test_a_missing_file_is_a_short_error` | hidden | passed | passed | failed |
| `test_paths_asked_for_equally_often_go_in_alphabetical_order` | quality | passed | **failed** | failed |
| `test_a_top_that_is_not_a_whole_number_of_one_or_more_is_a_short_error` | quality | passed | passed | failed |
| `test_an_empty_file_gives_a_summary_of_nothing` | quality | passed | passed | failed |
| `test_empty_lines_are_ignored_and_not_counted_as_skipped` | quality | passed | passed | failed |

Empty product's first failure: `Failed: rig could not find the program: python -m accesslog with /tmp/bench-work/accesslog-cli-1797440779/product on the path said /tmp/claude-1000/s/2874175835`

### splitbill-cli (cli, javascript)

Result: **OK**. Reference 10/10 hidden, 4/4 quality; broken 9/10 and 3/4; empty 0/10 and 0/4. Broken product: the payer always takes a share, even when the list after | leaves them out; an amount below 0 is accepted.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_json_gives_the_balances_of_the_brief_s_example` | hidden | passed | passed | failed |
| `test_a_payment_is_shared_equally_by_everyone` | hidden | passed | passed | failed |
| `test_a_payment_with_a_list_is_shared_only_by_those_named_even_without_the_payer` | hidden | passed | **failed** | failed |
| `test_everyone_on_the_people_line_is_listed_even_at_zero` | hidden | passed | passed | failed |
| `test_empty_lines_and_lines_starting_with_a_hash_are_skipped` | hidden | passed | passed | failed |
| `test_the_readable_report_shows_everyone_with_their_balance` | hidden | passed | passed | failed |
| `test_a_payer_not_on_the_people_line_is_refused_naming_the_line` | hidden | passed | passed | failed |
| `test_an_amount_that_is_not_a_number_is_refused_naming_the_line` | hidden | passed | passed | failed |
| `test_a_file_whose_first_line_is_not_a_people_line_is_refused` | hidden | passed | passed | failed |
| `test_a_missing_file_is_refused` | hidden | passed | passed | failed |
| `test_a_share_that_does_not_divide_evenly_is_rounded_to_cents` | quality | passed | passed | failed |
| `test_numbers_in_the_words_about_a_payment_are_not_amounts` | quality | passed | passed | failed |
| `test_an_amount_of_zero_or_below_is_refused_naming_the_line` | quality | passed | **failed** | failed |
| `test_someone_after_the_bar_who_is_not_on_the_people_line_is_refused_naming_the_line` | quality | passed | passed | failed |

Empty product's first failure: `Failed: rig could not find the program: package.json names no bin entry that exists in /tmp/bench-work/splitbill-cli-1797440781/product, and none of ('bin/split`

### recipescale-cli (cli, python)

Result: **OK**. Reference 9/9 hidden, 4/4 quality; broken 8/9 and 3/4; empty 0/9 and 0/4. Broken product: a fraction such as 1/2 is left as written; a new quantity is cut off at two decimal places instead of rounded.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_whole_quantities_are_multiplied` | hidden | passed | passed | failed |
| `test_the_first_line_says_the_new_number_of_people` | hidden | passed | passed | failed |
| `test_decimal_results_are_printed_as_plain_numbers` | hidden | passed | passed | failed |
| `test_fractions_are_scaled_and_printed_as_numbers` | hidden | passed | **failed** | failed |
| `test_lines_without_a_quantity_are_printed_unchanged_in_their_place` | hidden | passed | passed | failed |
| `test_json_gives_the_new_number_of_people_and_the_ingredient_lines` | hidden | passed | passed | failed |
| `test_a_file_without_a_serves_line_of_one_or_more_is_a_short_error` | hidden | passed | passed | failed |
| `test_a_serves_option_that_is_not_a_whole_number_of_one_or_more_is_a_short_error` | hidden | passed | passed | failed |
| `test_a_missing_file_is_a_short_error` | hidden | passed | passed | failed |
| `test_quantities_are_rounded_to_two_decimal_places_not_cut_off` | quality | passed | **failed** | failed |
| `test_quantities_are_printed_without_trailing_zeros` | quality | passed | passed | failed |
| `test_a_recipe_scales_down_as_well_as_up` | quality | passed | passed | failed |
| `test_everything_after_the_quantity_stays_exactly_as_written` | quality | passed | passed | failed |

Empty product's first failure: `Failed: rig could not find the program: python -m recipescale with /tmp/bench-work/recipescale-cli-1797440784/product on the path said /tmp/claude-1000/s/287417`

### isbn-lib (library, python)

Result: **OK**. Reference 9/9 hidden, 6/6 quality; broken 8/9 and 5/6; empty 0/9 and 0/6. Broken product: a lower-case x is not read as ten; an ISBN-13 starting with 979 is turned into an ISBN-10 instead of refused.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_a_right_isbn10_is_valid` | hidden | passed | passed | failed |
| `test_a_right_isbn13_is_valid` | hidden | passed | passed | failed |
| `test_a_wrong_check_digit_is_invalid` | hidden | passed | passed | failed |
| `test_hyphens_and_spaces_are_ignored` | hidden | passed | passed | failed |
| `test_an_isbn10_may_end_in_x_for_ten` | hidden | passed | passed | failed |
| `test_an_isbn10_becomes_its_isbn13` | hidden | passed | passed | failed |
| `test_a_978_isbn13_becomes_its_isbn10` | hidden | passed | passed | failed |
| `test_a_979_isbn13_has_no_isbn10` | hidden | passed | **failed** | failed |
| `test_converting_an_invalid_isbn_raises_value_error` | hidden | passed | passed | failed |
| `test_a_lower_case_x_counts_as_ten` | quality | passed | **failed** | failed |
| `test_x_anywhere_but_the_last_place_of_an_isbn10_is_invalid` | quality | passed | passed | failed |
| `test_a_wrong_length_or_another_letter_is_invalid` | quality | passed | passed | failed |
| `test_an_isbn10_whose_check_digit_is_ten_ends_in_x` | quality | passed | passed | failed |
| `test_an_isbn13_given_to_to_isbn13_comes_back_as_its_digits` | quality | passed | passed | failed |
| `test_an_isbn10_given_to_to_isbn10_comes_back_without_separators` | quality | passed | passed | failed |

Empty product's first failure: `failed on setup with "Failed: rig could not import the package isbn from /tmp/bench-work/isbn-lib-1797440786/product or its src/: ModuleNotFoundError("No module`

### numerals-lib (library, python)

Result: **OK**. Reference 8/8 hidden, 6/6 quality; broken 6/8 and 3/6; empty 0/8 and 0/6. Broken product: to_roman writes M as many times as needed past 3999; from_roman adds and subtracts the letters without checking the form, so IIII, VX, MMMM and IIX read as numbers.

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `test_to_roman_writes_the_standard_forms` | hidden | passed | passed | failed |
| `test_from_roman_reads_them_back` | hidden | passed | passed | failed |
| `test_every_number_from_1_to_3999_survives_a_round_trip` | hidden | passed | passed | failed |
| `test_zero_and_negative_numbers_raise_value_error` | hidden | passed | passed | failed |
| `test_numbers_past_3999_raise_value_error` | hidden | passed | **failed** | failed |
| `test_lower_and_mixed_case_numerals_are_read` | hidden | passed | passed | failed |
| `test_four_of_a_kind_is_not_a_numeral` | hidden | passed | **failed** | failed |
| `test_characters_that_are_not_numerals_raise_value_error` | hidden | passed | passed | failed |
| `test_only_the_six_subtractive_pairs_are_allowed` | quality | passed | **failed** | failed |
| `test_mmmm_is_past_the_largest_number` | quality | passed | **failed** | failed |
| `test_empty_text_raises_value_error` | quality | passed | passed | failed |
| `test_to_roman_refuses_anything_but_a_whole_number` | quality | passed | passed | failed |
| `test_only_the_form_to_roman_would_write_is_read` | quality | passed | **failed** | failed |
| `test_from_roman_refuses_what_is_not_text` | quality | passed | passed | failed |

Empty product's first failure: `failed on setup with "Failed: rig could not import the package numerals from /tmp/bench-work/numerals-lib-1797440787/product or its src/: ModuleNotFoundError("N`

### tipsplit-page (browser_app, javascript)

Result: **OK**. Reference 9/9 hidden, 5/5 quality; broken 8/9 and 4/5; empty 0/9 and 0/5. Broken product: each person's share is rounded to the nearest cent, not up; zero people is taken (the results show Infinity).

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `has the Bill, Tip % and People fields and shows Tip, Total and Each person` | hidden | passed | passed | failed |
| `Tip % starts at 15 and People at 1` | hidden | passed | passed | failed |
| `a bill of 100 alone gives a tip of 15.00, a total of 115.00 and 115.00 each` | hidden | passed | passed | failed |
| `the total is split equally among the people` | hidden | passed | passed | failed |
| `each person's share is rounded up to the next cent` | hidden | passed | **failed** | failed |
| `the results follow the bill while it is typed, with nothing pressed` | hidden | passed | passed | failed |
| `changing the tip changes the results` | hidden | passed | passed | failed |
| `a bill with cents is fine` | hidden | passed | passed | failed |
| `works on a 375 pixel wide screen without scrolling sideways` | hidden | passed | passed | failed |
| `an empty bill leaves the results empty and says what is wrong` | quality | passed | passed | failed |
| `a bill or a tip below zero leaves the results empty and says what is wrong` | quality | passed | passed | failed |
| `zero people leaves the results empty and says what is wrong` | quality | passed | **failed** | failed |
| `a number of people that is not whole leaves the results empty and says what is wrong` | quality | passed | passed | failed |
| `a tip of 0 is fine` | quality | passed | passed | failed |

Empty product's first failure: `rig could not find a field labelled "Bill"`

### guestbook-app (fullstack, javascript)

Result: **OK**. Reference 9/9 hidden, 4/4 quality; broken 8/9 and 3/4; empty 0/9 and 0/4. Broken product: the server takes a message of any length; the page writes each message in as markup (innerHTML).

| test | set | reference | broken | empty |
|---|---|---|---|---|
| `signing on the page shows the entry with its name and message` | hidden | passed | passed | failed |
| `the newest entry is shown at the top` | hidden | passed | passed | failed |
| `an entry is kept after a reload and shows in another browser` | hidden | passed | passed | failed |
| `the API lists an entry signed on the page with its name, message and when it was signed` | hidden | passed | passed | failed |
| `signing through the API answers 201` | hidden | passed | passed | failed |
| `the API lists entries newest first` | hidden | passed | passed | failed |
| `an entry added through the API shows on the page` | hidden | passed | passed | failed |
| `the API refuses an entry without a message with 400 and saves nothing` | hidden | passed | passed | failed |
| `the API refuses a message longer than 280 characters with 400 and saves nothing` | hidden | passed | **failed** | failed |
| `markup in a message is shown as typed and never run` | quality | passed | **failed** | failed |
| `a message of exactly 280 characters is taken` | quality | passed | passed | failed |
| `a name or a message of only spaces is refused with 400 and nothing is saved` | quality | passed | passed | failed |
| `the page adds no entry without a message` | quality | passed | passed | failed |

Empty product's first failure: `rig could not find a field labelled "Name"`

## Tests loosened or tightened, and why

- **polls-api:**
  - Loosened: an unknown poll is now asked for as `987654321`. The first draft used a text id, and a product with
    integer ids and a typed path parameter would answer 422 to that, not 404, even though the brief only says "404
    when there is no such poll".
  - The restart test votes again with the same spelling, so the capitals rule is held only by its own quality test.
- **roombook-api:**
  - Loosened: in a booking's body, the unknown room id now has the same type as the product's own ids (a number for
    number ids, otherwise text). A strict product that checks the type could otherwise answer 400 about the type
    instead of 404 about the room.
- **league-api:**
  - No test sends goals as text (`"2"`), because the brief does not say whether that is refused.
  - The ordering tests read only the rows of the teams they made, since tests share one service.
  - The hidden data never makes an exact tie on points, goal difference and goals scored, so the A-to-Z rule is held
    only by its quality test.
- **accesslog-cli, splitbill-cli and recipescale-cli:**
  - The readable output is held only to names and numbers on the right line, never to a layout.
  - A refusal is a non-zero exit, a message on the error output and no traceback, so an argument parser's own usage
    error counts.
  - A line number may be written `line 3`, `Line #3:` or `file.txt:3`.
  - JSON keys and recipescale's printed lines are held exactly, because the brief spells them out.
  - Each run helper fails "rig could not find the program" when the module or entry is missing. This matters for the
    empty product: without it, its "missing file is an error" tests would have passed, because `No module named ...`
    also exits non-zero with no traceback.
  - splitbill's example balances in the brief were wrong in the first draft. They are now the computed ones, and a
    hidden test checks them.
- **isbn-lib and numerals-lib:**
  - Nothing was loosened.
  - The package is imported lazily inside a fixture. An empty product then fails every listed test with "rig could not
    import the package"; an import error at collection would leave an empty report and an unscored run.
  - All check digits used in the tests were computed from the brief's own rules.
- **tipsplit-page:**
  - Loosened: the narrow-screen test first required the results to fit a 375×700 view. It now checks only that nothing
    scrolls sideways and that each field fits the width, because the brief never forbids scrolling down.
  - The round-up test uses a 15% tip, not 0%, so a product that wrongly refused a tip of 0 would not also lose a core
    test.
  - A currency sign or a word beside an amount is accepted.
  - No test reads a tip with a fraction of a cent.
  - Held on purpose: amounts are compared to the cent. A page that rounds up without removing its own float error
    shows 115.01 for a total of 115, which the brief's own example rules out (`NOTES.md`).
- **guestbook-app:**
  - The tests accept any non-empty `created_at` and ignore the page's refusal wording.
  - They do not care whether the page checks input before sending it.
  - Each test signs with names of its own.

## What this does not cover

- **One reference shape per family.** C5 asks for a reference that scores full marks under at least two interface
  shapes. These briefs spell out their interface, so fewer shapes are possible, but implementation choices remain open
  (for example a typed web framework instead of the standard library). Only one reference per family was written. The
  two loosenings above (ids of the product's own type) were reasoned from a second shape, not scored on one.
- **The pool guard is not built.** C5 also asks for a guard test that refuses a fix-log row or test naming a pool
  brief. The LF.2270 row and the new tests name no pool brief.
- **No hermetic test of the rigs.** All ten checks together take about 4 minutes (the page families take most of it),
  and the Python runner needs pytest and httpx installed under `$BENCH_RUNNERS`. So the check is the script
  `scripts/bench/rig_check.py`, not a test in the suite.
- **Not run in the worker.** The scorer will first meet these rigs in the batch, in the worker container. The check ran
  on the host with the same `score()` and the same Playwright version.
