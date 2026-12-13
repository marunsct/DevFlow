# Workshop sign-ups

I run weekend pottery and woodworking workshops at our community centre, and every workshop has a fixed number of
places. Today people sign up on a paper sheet pinned to the door, and it is a mess. I'd like a small backend service
that our website and the laptop at the front desk can talk to over HTTP with JSON. It only runs on our own network, so
no logins.

I need to add a workshop with its name and how many places it has, and to see all the workshops with how many places
are still free in each. People sign up for a workshop with their name. While there are places left they get one; once
it is full they go on a waiting list, first come, first served. Anyone can cancel. When someone with a place cancels,
the first person on the waiting list gets that place straight away. For each workshop I need to see who has a place and
who is waiting, in order.

The same person can't sign up twice for one workshop, but they can sign up for different ones. Refuse anything that
makes no sense, like a workshop with no name or with no places, or a sign-up without a name, and save nothing then. If
someone asks about a workshop that doesn't exist, or cancels when they aren't signed up, say so. Nothing may be lost
when the service restarts.

Python, please.
