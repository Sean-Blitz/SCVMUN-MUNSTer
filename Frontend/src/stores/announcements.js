import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import apiClient from '@/api/client'
import { useAuthStore } from '@/stores/auth'

export const ANNOUNCEMENT_ROLES = ['delegate', 'advisor', 'chair']

/**
 * The recipient side of full-screen announcements.
 *
 * An account's server acknowledgement decides whether the panel is required (auto-open)
 * or merely available through the bell. The browser does not keep a "seen" flag of its own.
 */
export const useAnnouncementsStore = defineStore('announcements', () => {
  const auth = useAuthStore()

  const message = ref(null)
  const reviewOpen = ref(false)
  const loaded = ref(false)
  const acknowledging = ref(false)
  const ackError = ref('')
  const imageUrl = ref(null)
  const imageLoading = ref(false)
  const imageError = ref(false)

  let inFlight = null
  let imageRequestId = 0
  let loadedImageId = null
  let loadingImageId = null
  let sessionEpoch = 0

  const isEligible = computed(
    () => auth.isLoggedIn && ANNOUNCEMENT_ROLES.includes(auth.userRole)
  )
  const hasMessage = computed(() => Boolean(message.value))
  const isRequired = computed(() => Boolean(message.value) && !message.value.acknowledged)
  const panelOpen = computed(() => isRequired.value || reviewOpen.value)
  const imageAlt = computed(() => message.value?.image?.alt || '')

  const releaseImage = () => {
    if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
    imageUrl.value = null
    loadedImageId = null
  }

  const clear = () => {
    sessionEpoch += 1
    inFlight = null
    imageRequestId += 1
    releaseImage()
    message.value = null
    reviewOpen.value = false
    loaded.value = false
    acknowledging.value = false
    ackError.value = ''
    imageLoading.value = false
    imageError.value = false
    loadingImageId = null
  }

  const loadImage = async (imageId) => {
    const announcementId = message.value.id
    const requestId = ++imageRequestId
    loadingImageId = imageId
    imageLoading.value = true
    imageError.value = false
    try {
      const response = await apiClient.get(`/announcements/${announcementId}/image`, {
        responseType: 'blob',
        suppressErrorToast: true
      })
      if (requestId !== imageRequestId) return
      releaseImage()
      imageUrl.value = URL.createObjectURL(response.data)
      loadedImageId = imageId
    } catch {
      if (requestId !== imageRequestId) return
      imageError.value = true
    } finally {
      if (requestId === imageRequestId) {
        imageLoading.value = false
        loadingImageId = null
      }
    }
  }

  const syncImage = (incoming) => {
    const nextId = incoming?.image?.id || null
    if (!nextId) {
      imageRequestId += 1
      releaseImage()
      imageLoading.value = false
      imageError.value = false
      loadingImageId = null
      return
    }
    if (loadedImageId === nextId && imageUrl.value) return
    if (loadingImageId === nextId) return
    releaseImage()
    loadImage(nextId)
  }

  const applyIncoming = (incoming) => {
    const previous = message.value
    const revisionChanged =
      !previous ||
      previous.id !== incoming?.id ||
      previous.revision !== incoming?.revision

    message.value = incoming
    if (!incoming) {
      reviewOpen.value = false
      ackError.value = ''
      syncImage(null)
    } else {
      if (revisionChanged || (!previous.acknowledged && incoming.acknowledged)) {
        reviewOpen.value = false
        ackError.value = ''
      }
      syncImage(incoming)
    }
    loaded.value = true
  }

  const refresh = async () => {
    if (!isEligible.value) return
    if (inFlight) return inFlight

    const role = auth.userRole
    const epoch = sessionEpoch
    const request = (async () => {
      try {
        const response = await apiClient.get('/announcements/current', {
          suppressErrorToast: true
        })
        if (epoch !== sessionEpoch || !isEligible.value || auth.userRole !== role) return
        applyIncoming(response.data.messages?.[role] ?? null)
      } catch {
        // Keep the last authoritative state. The next successful poll repairs it.
      } finally {
        if (inFlight === request) inFlight = null
      }
    })()
    inFlight = request
    return request
  }

  const acknowledge = async () => {
    if (!isRequired.value || acknowledging.value) return
    const target = message.value
    const epoch = sessionEpoch
    acknowledging.value = true
    ackError.value = ''
    try {
      await apiClient.post(
        `/announcements/${target.id}/acknowledge`,
        { revision: target.revision },
        { suppressErrorToast: true }
      )
      if (
        epoch === sessionEpoch &&
        message.value?.id === target.id &&
        message.value?.revision === target.revision
      ) {
        message.value = { ...message.value, acknowledged: true }
        reviewOpen.value = false
      }
    } catch (error) {
      if (epoch !== sessionEpoch) return
      const status = error.response?.status
      if (status === 404) {
        clear()
      } else if (status === 409) {
        await refresh()
        if (message.value?.id === target.id && message.value?.revision === target.revision) {
          ackError.value = 'The announcement changed. Reload it and confirm the latest version.'
        }
      } else {
        ackError.value = 'We could not save your acknowledgement. Check your connection and try again.'
      }
    } finally {
      if (epoch === sessionEpoch) acknowledging.value = false
    }
  }

  const toggleReview = () => {
    if (!message.value?.acknowledged) return
    reviewOpen.value = !reviewOpen.value
  }

  const closeReview = () => {
    if (message.value?.acknowledged) reviewOpen.value = false
  }

  return {
    message,
    loaded,
    reviewOpen,
    acknowledging,
    ackError,
    imageUrl,
    imageLoading,
    imageError,
    imageAlt,
    isEligible,
    hasMessage,
    isRequired,
    panelOpen,
    refresh,
    acknowledge,
    toggleReview,
    closeReview,
    clear
  }
})
