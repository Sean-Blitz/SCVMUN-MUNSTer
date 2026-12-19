// PLACEHOLDER PROGRAM CONTENT
//
// Every section on the Event Program page reads from an object with this shape. The exact
// HTTP response is still to be decided; until then this module supplies the placeholder
// copy. When the endpoint exists, replace the value held in EventProgramView's `program`
// ref with that response - the template and layout stay as they are.
//
// Text sections share one shape:
//   { title, body, members?, topImage?, bottomImage? }
// `members` is an optional list rendered after the body (directors, special thanks).
// `topImage` / `bottomImage` are optional `{ url, alt }` objects: an image above or below
// the text box's content. When there is no image (or the url is empty) the panel renders
// its text alone. Schedule days accept the same two optional image fields. All text
// fields are plain strings and keep their line breaks.

export const placeholderProgram = {
  conferenceName: 'SCVMUN Munster',

  letter: {
    title: 'Letter from the Secretary General',
    body: `Dear delegates, advisors, and guests,

Placeholder for the Secretary General's welcome letter. Replace this text with the conference's opening message - a warm welcome, a short reflection on this year's theme, and what delegates can look forward to across the two days.

A second paragraph can thank schools for travelling, acknowledge the Secretariat's work, and set the tone for debate and diplomacy.

We look forward to welcoming you to the conference.`,
    topImage: null,
    bottomImage: null
  },

  specialThanks: {
    title: 'Special Thanks',
    body: `Placeholder for the opening of the Special Thanks section. Use this space to thank the schools, advisors, sponsors and volunteers whose support makes the conference possible.`,
    members: [
      {
        name: 'School Name',
        role: 'Participating School',
        bio: 'Placeholder for a short thank-you to this school.'
      },
      {
        name: 'Sponsor Name',
        role: 'Sponsor',
        bio: 'Placeholder for a short note about this sponsor.'
      },
      {
        name: 'Volunteer Group',
        role: 'Volunteers',
        bio: 'Placeholder for a thank-you to the volunteers.'
      }
    ],
    topImage: null,
    bottomImage: null
  },

  directors: {
    title: 'Directors',
    body: 'Placeholder for a short introduction to the Secretariat and the team behind the conference.',
    members: [
      { name: 'Director Name', role: 'Secretary-General', bio: 'Placeholder for a short biography.' },
      { name: 'Director Name', role: 'Under-Secretary-General', bio: 'Placeholder for a short biography.' },
      { name: 'Director Name', role: 'Director of Delegate Affairs', bio: 'Placeholder for a short biography.' },
      { name: 'Director Name', role: 'Director of Committees', bio: 'Placeholder for a short biography.' }
    ],
    topImage: null,
    bottomImage: null
  },

  schedule: [
    {
      title: 'Day 1',
      date: 'Date to be announced',
      topImage: null,
      bottomImage: null,
      items: [
        { time: '08:30', title: 'Registration & check-in', location: 'Location to be announced' },
        { time: '09:30', title: 'Opening ceremony', location: 'Location to be announced' },
        { time: '10:30', title: 'Committee session I', location: 'Location to be announced' },
        { time: '12:30', title: 'Lunch break', location: 'Location to be announced' },
        { time: '13:30', title: 'Committee session II', location: 'Location to be announced' },
        { time: '17:00', title: 'Day 1 closes', location: 'Location to be announced' }
      ]
    },
    {
      title: 'Day 2',
      date: 'Date to be announced',
      topImage: null,
      bottomImage: null,
      items: [
        { time: '09:00', title: 'Committee session III', location: 'Location to be announced' },
        { time: '11:00', title: 'Guest speaker session', location: 'Location to be announced' },
        { time: '12:30', title: 'Lunch break', location: 'Location to be announced' },
        { time: '13:30', title: 'Committee session IV', location: 'Location to be announced' },
        { time: '16:00', title: 'Closing ceremony & awards', location: 'Location to be announced' }
      ]
    }
  ],

  committeeMap: {
    title: 'Committee Rooms',
    placeholder: 'Placeholder for the selected committee room map. Each committee image is supplied by the admin.',
    committees: [
      { name: 'Committee One', imageUrl: '', imageAlt: 'Room map for Committee One' },
      { name: 'Committee Two', imageUrl: '', imageAlt: 'Room map for Committee Two' },
      { name: 'Committee Three', imageUrl: '', imageAlt: 'Room map for Committee Three' },
      { name: 'Committee Four', imageUrl: '', imageAlt: 'Room map for Committee Four' }
    ]
  },

  guestSpeaker: {
    title: 'About our Guest Speaker',
    body: `Placeholder for the guest speaker introduction. This section can hold a short biography, the speaker's field of expertise, and a preview of the session they will lead.

Add a second paragraph for a quote, a talk title, or the topics the speaker plans to discuss with delegates.`,
    topImage: null,
    bottomImage: null
  },

  fundraiser: {
    title: 'Fundraiser',
    body: `Placeholder for the fundraiser section. Use this space to describe the cause, how delegates can take part, and the difference the conference hopes to make.

A second paragraph can include collection details, a fundraising target, or a thank-you to everyone who contributes.`,
    topImage: null,
    bottomImage: null
  },

  importantNotes: {
    title: 'Important Notes',
    body: `Placeholder for important notes. Use this section for reminders about deadlines, conduct, accessibility, transport and anything else delegates need to know during the conference.

Each note can be separated by a line break so the list stays easy to scan.`,
    topImage: null,
    bottomImage: null
  },

  restaurants: {
    title: 'Nearby Restaurants',
    imageUrl: '',
    imageAlt: 'Map of nearby restaurants',
    placeholder: 'Placeholder for a static map of nearby restaurants.',
    caption: 'Add walking distances, opening hours or a short note about where delegates can eat.'
  }
}
