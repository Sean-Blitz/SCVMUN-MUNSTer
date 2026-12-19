<template>
  <div class="admin-dashboard">
    <div class="admin-page">
      <header class="page-header">
        <h1>Admin Dashboard</h1>
      </header>

      <!-- VIEW TOGGLE -->
      <div class="toggle-container">
        <button
          :class="['toggle-btn', { active: activeTab === 'diagnostics' }]"
          @click="switchTab('diagnostics')"
        >
          Diagnostics
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'hashes' }]"
          @click="switchTab('hashes')"
        >
          Schools Management
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'awards' }]"
          @click="switchTab('awards')"
        >
          Awards Overview
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'displays' }]"
          @click="switchTab('displays')"
        >
          Displays
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'program' }]"
          @click="switchTab('program')"
        >
          Event Program
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'committees' }]"
          @click="switchTab('committees')"
        >
          Committees
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'rubrics' }]"
          @click="switchTab('rubrics')"
        >
          Rubrics
        </button>
        <button
          :class="['toggle-btn', { active: activeTab === 'waivers' }]"
          @click="switchTab('waivers')"
        >
          Waivers
        </button>
      </div>

      <KeepAlive>
        <component :is="activeComponent" />
      </KeepAlive>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import AwardsTab from './tabs/AwardsTab.vue'
import CommitteesTab from './tabs/CommitteesTab.vue'
import DiagnosticsTab from './tabs/DiagnosticsTab.vue'
import DisplaysTab from './tabs/DisplaysTab.vue'
import ProgramTab from './tabs/ProgramTab.vue'
import RubricsTab from './tabs/RubricsTab.vue'
import WaiversTab from './tabs/WaiversTab.vue'
import SchoolsTab from './tabs/SchoolsTab.vue'
import './admin-dashboard.css'

// One component per tab. Kept alive rather than re-created so that switching tabs does not
// throw away a half-filled form - which is how the single-component version behaved, and why
// the tabs' own entry hooks (`onActivated`) refresh data instead of relying on a remount.
const tabs = {
  diagnostics: DiagnosticsTab,
  hashes: SchoolsTab,
  committees: CommitteesTab,
  awards: AwardsTab,
  // Delegate Content + Timeline, grouped by the role each display serves.
  displays: DisplaysTab,
  program: ProgramTab,
  rubrics: RubricsTab,
  waivers: WaiversTab
}

// Tab ids keep their historical names ('hashes' is Schools Management) so the ids in the
// markup and any saved links do not change.
const activeTab = ref('diagnostics')
const activeComponent = computed(() => tabs[activeTab.value])

const switchTab = (tab) => {
  activeTab.value = tab
}
</script>
