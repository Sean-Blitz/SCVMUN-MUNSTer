"""The Event Program's starting content.

This is the copy served until an admin saves the program for the first time; after that
the document comes from `program_content.content`. It mirrors the shape the public page
reads, with no images attached yet. Text can be edited from Admin -> Event Program and
each year's content lives in Postgres, not here.
"""


def default_program_content() -> dict:
    """Return a fresh copy of the default Event Program document.

    A function rather than a module-level dict so a caller cannot mutate the shared
    default (or one request's response) into the next.
    """
    return {
        "conferenceName": "SCVMUN Munster",
        "letter": {
            "title": "Letter from the Secretary General",
            "body": (
                "Dear delegates, advisors, and guests,\n\n"
                "Placeholder for the Secretary General's welcome letter. Replace this text "
                "with the conference's opening message - a warm welcome, a short reflection "
                "on this year's theme, and what delegates can look forward to across the "
                "two days.\n\n"
                "A second paragraph can thank schools for travelling, acknowledge the "
                "Secretariat's work, and set the tone for debate and diplomacy.\n\n"
                "We look forward to welcoming you to the conference."
            ),
            "members": [],
            "topImage": None,
            "bottomImage": None,
        },
        "specialThanks": {
            "title": "Special Thanks",
            "body": (
                "Placeholder for the opening of the Special Thanks section. Use this space "
                "to thank the schools, advisors, sponsors and volunteers whose support "
                "makes the conference possible."
            ),
            "members": [
                {
                    "name": "School Name",
                    "role": "Participating School",
                },
                {
                    "name": "Sponsor Name",
                    "role": "Sponsor",
                },
                {
                    "name": "Volunteer Group",
                    "role": "Volunteers",
                },
            ],
            "topImage": None,
            "bottomImage": None,
        },
        "directors": {
            "title": "Directors",
            "body": (
                "Placeholder for a short introduction to the Secretariat and the team "
                "behind the conference."
            ),
            "members": [
                {
                    "name": "Director Name",
                    "role": "Secretary-General",
                },
                {
                    "name": "Director Name",
                    "role": "Under-Secretary-General",
                },
                {
                    "name": "Director Name",
                    "role": "Director of Delegate Affairs",
                },
                {
                    "name": "Director Name",
                    "role": "Director of Committees",
                },
            ],
            "topImage": None,
            "bottomImage": None,
        },
        "schedule": [
            {
                "title": "Day 1",
                "date": "Date to be announced",
                "topImage": None,
                "bottomImage": None,
                "items": [
                    {
                        "time": "08:30",
                        "title": "Registration & check-in",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "09:30",
                        "title": "Opening ceremony",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "10:30",
                        "title": "Committee session I",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "12:30",
                        "title": "Lunch break",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "13:30",
                        "title": "Committee session II",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "17:00",
                        "title": "Day 1 closes",
                        "location": "Location to be announced",
                    },
                ],
            },
            {
                "title": "Day 2",
                "date": "Date to be announced",
                "topImage": None,
                "bottomImage": None,
                "items": [
                    {
                        "time": "09:00",
                        "title": "Committee session III",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "11:00",
                        "title": "Guest speaker session",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "12:30",
                        "title": "Lunch break",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "13:30",
                        "title": "Committee session IV",
                        "location": "Location to be announced",
                    },
                    {
                        "time": "16:00",
                        "title": "Closing ceremony & awards",
                        "location": "Location to be announced",
                    },
                ],
            },
        ],
        "committeeMap": {
            "title": "Committee Rooms",
            "placeholder": (
                "Placeholder for the selected committee room map. Each committee image is "
                "supplied by the admin."
            ),
            "committees": [
                {
                    "name": "Committee One",
                    "image": None,
                    "pingUrl": "",
                },
                {
                    "name": "Committee Two",
                    "image": None,
                    "pingUrl": "",
                },
                {
                    "name": "Committee Three",
                    "image": None,
                    "pingUrl": "",
                },
                {
                    "name": "Committee Four",
                    "image": None,
                    "pingUrl": "",
                },
            ],
        },
        "guestSpeaker": {
            "title": "About our Guest Speaker",
            "body": (
                "Placeholder for the guest speaker introduction. This section can hold a "
                "short biography, the speaker's field of expertise, and a preview of the "
                "session they will lead.\n\n"
                "Add a second paragraph for a quote, a talk title, or the topics the "
                "speaker plans to discuss with delegates."
            ),
            "members": [],
            "topImage": None,
            "bottomImage": None,
        },
        "fundraiser": {
            "title": "Fundraiser",
            "body": (
                "Placeholder for the fundraiser section. Use this space to describe the "
                "cause, how delegates can take part, and the difference the conference "
                "hopes to make.\n\n"
                "A second paragraph can include collection details, a fundraising target, "
                "or a thank-you to everyone who contributes."
            ),
            "members": [],
            "topImage": None,
            "bottomImage": None,
        },
        "importantNotes": {
            "title": "Important Notes",
            "body": (
                "Placeholder for important notes. Use this section for reminders about "
                "deadlines, conduct, accessibility, transport and anything else delegates "
                "need to know during the conference.\n\n"
                "Each note can be separated by a line break so the list stays easy to scan."
            ),
            "members": [],
            "topImage": None,
            "bottomImage": None,
        },
        "restaurants": {
            "title": "Nearby Restaurants",
            "items": [
                {
                    "name": "Restaurant Name",
                    "description": (
                        "Placeholder for a short paragraph about this restaurant: what it "
                        "serves, why delegates might like it, and anything useful to know "
                        "before setting out."
                    ),
                    "pingUrl": "",
                },
                {
                    "name": "Another Restaurant",
                    "description": (
                        "Add another paragraph here. A Google Maps ping link can be pasted "
                        "into the field as well, so delegates can open directions in Maps."
                    ),
                    "pingUrl": "",
                },
            ],
        },
    }
