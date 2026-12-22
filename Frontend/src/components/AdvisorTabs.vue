<template>
  <div class="advisor-tabs">
    <button
      type="button"
      class="tabs-toggle"
      aria-label="Advisor sections"
      aria-controls="advisor-tabs-menu"
      :aria-expanded="open"
      @click="open = !open"
    >
      <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor"
           stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
        <path v-if="!open" d="M4 7h16M4 12h16M4 17h16" />
        <path v-else d="m6 6 12 12M18 6 6 18" />
      </svg>
    </button>

    <nav
      id="advisor-tabs-menu"
      class="toggle-container"
      :class="{ 'is-open': open }"
      aria-label="Advisor sections"
    >
      <button
        v-for="tab in tabs"
        :key="tab.name"
        type="button"
        class="toggle-btn"
        :class="{ active: route.name === tab.name }"
        @click="go(tab.name)"
      >
        {{ tab.label }}
      </button>
    </nav>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const open = ref(false)

const tabs = [
  { name: 'advisor-delegates', label: 'Delegates Overview' },
  { name: 'school-overview', label: 'School Overview' },
  { name: 'advisor-waivers', label: 'Waivers' }
]

const go = (name) => {
  open.value = false
  router.push({ name })
}
</script>

<style scoped>
/* Desktop: the three pills sit centred in normal flow. Phones: one hamburger button
   opens the same pills as a dropdown, matching the login screen's conference links. */
.advisor-tabs {
  position: relative;
  display: flex;
  justify-content: center;
}

.toggle-container {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  width: 100%;
}

.toggle-btn {
  min-width: 210px;
  padding: 10px 22px;
  border: 1px solid rgba(3, 4, 94, 0.09);
  border-radius: 999px;
  background-color: #ffffff;
  color: #63708c;
  font-family: inherit;
  font-size: 0.85em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    border-color 0.25s ease,
    color 0.25s ease,
    transform 0.25s ease;
}

.toggle-btn:hover:not(.active) {
  border-color: rgba(3, 4, 94, 0.18);
  color: #03045e;
  transform: translateY(-1px);
}

.toggle-btn.active {
  border-color: #03045e;
  background-color: #03045e;
  color: #ffffff;
}

.tabs-toggle {
  display: none;
}

@media (max-width: 768px) {
  .advisor-tabs {
    justify-content: flex-start;
  }

  .tabs-toggle {
    display: inline-grid;
    place-items: center;
    width: 44px;
    height: 44px;
    padding: 0;
    border: 1px solid rgba(3, 4, 94, 0.16);
    border-radius: 12px;
    background-color: #ffffff;
    color: #03045e;
    cursor: pointer;
  }

  .tabs-toggle:focus-visible {
    outline: 2px solid #009ddb;
    outline-offset: 2px;
  }

  .toggle-container {
    position: absolute;
    top: 52px;
    left: 0;
    z-index: 50;
    display: none;
    flex-direction: column;
    flex-wrap: nowrap;
    gap: 0;
    width: min(100%, 320px);
    padding: 6px;
    border: 1px solid rgba(255, 255, 255, 0.55);
    border-radius: 16px;
    background-color: rgba(255, 255, 255, 0.86);
    box-shadow: 0 18px 40px -18px rgba(3, 4, 94, 0.45);
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
  }

  .toggle-container.is-open {
    display: flex;
  }

  .toggle-btn {
    min-width: 0;
    padding: 12px 14px;
    border: none;
    border-bottom: 1px solid rgba(3, 4, 94, 0.08);
    border-radius: 0;
    background-color: transparent;
    text-align: left;
  }

  .toggle-btn:last-child {
    border-bottom: none;
  }

  .toggle-btn.active {
    border-radius: 10px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .toggle-btn {
    transition: none;
  }
}
</style>
