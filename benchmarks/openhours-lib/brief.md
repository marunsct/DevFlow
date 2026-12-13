# Opening hours

We run three small bike repair shops, and our website, our phone bot and the screen in the window all need to know
whether a shop is open. They all disagree. I'd like one small Python library called
`openhours` that all our programs can import.

I give it a shop's week written the way it hangs on our door, for example `Mon-Fri 09:00-17:30; Sat 10:00-14:00`, and
a date and time, and it tells me whether the shop is open at that moment. Days not mentioned are closed, and something
like `Sun closed` may be written too. Some days have a lunch break, written as `Wed 09:00-12:00, 13:00-18:00`. A shop
is open from its opening minute until just before its closing minute, and never past midnight. People type these by
hand, so allow small differences in spacing and capital letters, and hours like `9:00`.

When a shop is closed I also want to know when it next opens, and when it is open, when it next closes. Each shop has a
list of holiday dates when it stays closed all day, and those count for every question. A shop being renovated has
every day closed; then there is no next opening, so return None rather than search forever.

If the hours make no sense, like `Mon 25:00-26:00`, a day that doesn't exist, or a closing time before the opening
time, raise a ValueError. All times are the shop's own local time, with no time zones.
