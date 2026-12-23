<template>
<!-- FULL-SCREEN ANNOUNCEMENTS: the only display that intentionally interrupts the page. -->
<section class="displays-section">
  <AnnouncementManagerCard />
</section>

<!-- LOGIN SCREEN: the buttons in the blue strip above the cream panel, before sign-in. -->
<section class="displays-section">
  <header class="displays-section-head">
    <h2 class="displays-section-title">Login Screen</h2>
    <p class="displays-section-desc">
      The buttons at the very top of the public login screen. Each destination can be another
      conference site or a page inside this platform.
    </p>
  </header>

  <LoginLinksCard />
</section>

<!-- DELEGATES: the announcement bar and the links panel on the delegate dashboard. -->
<section class="displays-section">
  <header class="displays-section-head">
    <h2 class="displays-section-title">Delegates</h2>
    <p class="displays-section-desc">
      Delegates see these announcements and links on their dashboard: the bar across the top
      and the "Conference &amp; General Info" panel. The form on the left publishes a new line,
      and the list on the right shows what is already live.
    </p>
  </header>

  <div class="displays-grid">
    <BroadcastEditorCard />
    <BroadcastListCard />
  </div>
</section>

<!-- ADVISORS: the shared action checklist and each school's ticks against it. -->
<section class="displays-section">
  <header class="displays-section-head">
    <h2 class="displays-section-title">Advisors</h2>
    <p class="displays-section-desc">
      Every advisor's dashboard shows the action checklist below. Its lines are shared by all
      schools, while the ticks on the right are recorded per school.
    </p>
  </header>

  <div class="displays-grid">
    <ChecklistLabelsCard />
    <ChecklistProgressCard />
  </div>
</section>

<!-- CHAIRS: the conference timeline. One card, so it keeps the full width. -->
<section class="displays-section">
  <header class="displays-section-head">
    <h2 class="displays-section-title">Chairs</h2>
    <p class="displays-section-desc">
      Chairs see this schedule on their committee overview. The first line also sets the start
      time shown in the header countdown.
    </p>
  </header>

  <TimelineCard />
</section>
</template>

<script setup>
import { onActivated } from 'vue'
import AnnouncementManagerCard from './displays/AnnouncementManagerCard.vue'
import BroadcastEditorCard from './displays/BroadcastEditorCard.vue'
import BroadcastListCard from './displays/BroadcastListCard.vue'
import ChecklistLabelsCard from './displays/ChecklistLabelsCard.vue'
import ChecklistProgressCard from './displays/ChecklistProgressCard.vue'
import LoginLinksCard from './displays/LoginLinksCard.vue'
import TimelineCard from './displays/TimelineCard.vue'
import { useDisplaysOverview } from '../composables/useDisplaysOverview'

// The "Delegate Content" and "Timeline" tabs were the same job from three directions: what
// one role sees on their own dashboard. Grouping them by role keeps the card behaviour and
// puts the editor that publishes next to the list that shows what is live.
//
// The cards keep their feature state, but the entry refresh belongs here: one onActivated
// hook issues the single GET /admin/displays the whole tab reads. Draft flags in the shared
// overview store decide which sections of the response may replace local edits.
const { loadDisplays } = useDisplaysOverview()

onActivated(() => {
  loadDisplays()
})
</script>
