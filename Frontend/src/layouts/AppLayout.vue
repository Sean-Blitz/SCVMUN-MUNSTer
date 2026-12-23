<template>
  <div class="app-layout">
    <!-- PLATFORM BAR: every role preview carries the delegate dashboard's header. A real
         session (DEV_ROLE = null) keeps the shell's own navbar, and pages that draw their
         own header opt out of both. -->
    <PlatformBar v-if="showPlatformBar" />

    <!-- TOP GLOBAL NAVIGATION BAR (pages that carry their own header opt out of this one) -->
    <header v-else-if="!$route.meta.hideNavbar" class="global-navbar">
      <div class="navbar-left">
        <router-link to="/" class="logo-link">
          <!-- Fallback to placeholder if asset is missing -->
          <img 
            src="@/assets/logo.png" 
            alt="Conference Logo" 
            class="app-logo"
            @error="handleImageError"
          />
          <span class="brand-title">MUNSTer</span>
        </router-link>
      </div>

      <!-- CONFERENCE COUNTDOWN: the header's centre column -->
      <ConferenceCountdown class="nav-countdown" />

      <!-- CURRENT USER & SESSION INFO -->
      <div class="navbar-right">
        <div class="user-info">
          <span class="user-name">{{ currentUser.name }}</span>
          <span class="role-badge" :class="currentUser.role">{{ currentUser.role }}</span>
        </div>

        <AnnouncementBell />
        <ScreensaverButton />

        <button class="btn-logout" @click="handleLogout">
          Log out
        </button>
      </div>
    </header>

    <!-- MAIN ROUTER VIEWPORT -->
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore, isPreviewing } from '../stores/auth'
import ConferenceCountdown from '../components/ConferenceCountdown.vue'
import PlatformBar from '../components/PlatformBar.vue'
import ScreensaverButton from '../components/ScreensaverButton.vue'
import AnnouncementBell from '../components/AnnouncementBell.vue'
import { useLogout } from '../utils/useLogout'

const authStore = useAuthStore()
const route = useRoute()

const currentUser = computed(() => authStore.user || { name: 'Guest', role: 'none' })
const { handleLogout } = useLogout()

// Only a role preview swaps the shell's navbar for the platform bar; `null` means a real
// session, which keeps the navbar it has always had.
const showPlatformBar = computed(() => isPreviewing() && !route.meta.hideNavbar)
</script>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: #ffffff;
  color: #00007e93;
  font-family: var(--font-theme);
}

/* TOP NAVBAR */
.global-navbar {
  height: 76px;
  background-color: #ffffff;
  border-bottom: 1px solid #e8c604;
  padding: 0 24px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  position: sticky;
  top: 0;
  z-index: 100;
}

.navbar-left {
  display: flex;
  align-items: center;
  /* Left and right take equal share so the countdown sits in the true centre. */
  flex: 1;
  min-width: 0;
}

.logo-link {
  display: flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: #00007e93;
}

.app-logo {
  height: 54px;
  width: auto;
  object-fit: contain;
}

.brand-title {
  font-size: 1.35rem;
  font-weight: bold;
  letter-spacing: 0.5px;
  color: #00007e;
}

/* USER INFO & LOGOUT */
.navbar-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex: 1;
  min-width: 0;
  gap: 20px;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-name {
  font-size: 1rem;
  color: #00007e93;
  font-weight: 500;
}

.role-badge {
  font-size: 0.9rem;
  text-transform: uppercase;
  font-weight: bold;
  padding: 2px 8px;
  border-radius: 4px;
}

.role-badge.chair {
  background-color: #009ddbda;
  color: #00007e;
  border: 1px solid #009ddb;
}

.role-badge.admin {
  background-color: #00007e;
  color: #ffffff;
  border: 1px solid #e8c604;
}

.role-badge.delegate {
  background-color: #dcfce7;
  color: #166534;
  border: 1px solid #16a34a;
}

.btn-logout {
  background-color: #f5fafd;
  color: #ef4444;
  border: 1px solid #ef4444;
  padding: 6px 14px;
  border-radius: 4px;
  font-size: 0.9rem;
  font-weight: bold;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.2s ease;
}

.btn-logout:hover {
  background-color: #dc2626;
  color: #ffffff;
}

/* Narrow screens: the full navbar is wider than the viewport once its text is readable.
   Drop the countdown and the signed-in name first, then tighten the remaining chrome. */
@media (max-width: 980px) {
  .global-navbar {
    padding: 0 14px;
    gap: 10px;
  }

  .nav-countdown {
    display: none;
  }

  .app-logo {
    height: 42px;
  }

  .brand-title {
    font-size: 1.12rem;
    letter-spacing: 0.02em;
  }

  .navbar-right {
    gap: 10px;
  }

  .user-name {
    display: none;
  }

  .role-badge {
    font-size: 0.78rem;
    padding: 2px 6px;
  }

  .btn-logout {
    padding: 5px 9px;
    font-size: 0.82rem;
  }

  .navbar-right :deep(.screensaver-launcher) {
    display: none;
  }
}

/* Phones keep the same content but reclaim the shell's side padding. */
@media (max-width: 768px) {
  .main-content {
    padding: 12px;
  }
}

/* Phones: the logo already carries the brand, so keep the session actions readable. */
@media (max-width: 600px) {
  .brand-title {
    display: none;
  }

  .global-navbar {
    gap: 6px;
    padding: 0 10px;
  }

  .navbar-right {
    gap: 6px;
  }

  .btn-logout {
    padding: 5px 7px;
  }
}

@media (max-width: 360px) {
  .role-badge {
    display: none;
  }
}

/* MAIN VIEW CONTAINER */
.main-content {
  flex: 1;
  padding: 20px;
  box-sizing: border-box;
}
</style>
